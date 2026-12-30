// SwarmFlight: real-time flight of a drone swarm inside Gazebo's physics.
//
// Every physics step, for every drone:
//   wind      mean wind that grows with height, moving turbulence, gust fronts, downwash from drones above
//   sensing   position and velocity with small errors, like RTK GPS plus an inertial unit
//   control   script point -> wanted acceleration -> wanted lean -> four motor thrusts, with a wind observer
//   motors    each lags, saturates and drains the battery; thrust and drag are applied to the body as forces
// Gazebo integrates the motion. Nothing here sets a drone's position.
//
// Topics (see swarm/link.py):  in  /swarm/script (Bytes), /swarm/cmd (StringMsg)   out  /swarm/telemetry (Bytes)
#include <algorithm>
#include <array>
#include <cmath>
#include <cstring>
#include <memory>
#include <mutex>
#include <random>
#include <sstream>
#include <string>
#include <vector>
#include <gz/math/Pose3.hh>
#include <gz/msgs/bytes.pb.h>
#include <gz/msgs/material_color.pb.h>
#include <gz/msgs/stringmsg.pb.h>
#include <gz/plugin/Register.hh>
#include <gz/sim/Link.hh>
#include <gz/sim/Model.hh>
#include <gz/sim/System.hh>
#include <gz/sim/Util.hh>
#include <gz/sim/World.hh>
#include <gz/transport/Node.hh>

using V3 = gz::math::Vector3d;
using Q4 = gz::math::Quaterniond;
namespace sim = gz::sim;

namespace {
constexpr double G = 9.81, RHO = 1.06;                 // air density at Bengaluru's 900 m altitude
constexpr double MASS = 1.3, JX = 0.015, JZ = 0.025;   // placeholder drone; must match models/swarm_drone
constexpr double ARM = 0.21, TMAX = 7.0, KM = 0.016;   // motor radius m, max thrust per motor N, drag torque per N
constexpr double MOTOR_LAG = 0.035;
constexpr double DRAG1 = 0.10, DRAG2 = 0.5 * RHO * 0.035;     // rotor drag N/(m/s), body drag N/(m/s)^2
constexpr double KP = 2.4, KV = 2.8, WN = 10.0, ZETA = 0.9;   // position and attitude loops
constexpr double L1 = 8.0, L2 = 16.0;                         // wind observer
constexpr double MAX_LEAN = 0.5236;                           // 30 degrees, as in Icarus
constexpr double BATTERY_WH = 77.0;
constexpr int MODES = 24;

double dragForce(double u) { return DRAG1 * u + DRAG2 * u * u; }
double dragSpeed(double f) { return (-DRAG1 + std::sqrt(DRAG1 * DRAG1 + 4 * DRAG2 * f)) / (2 * DRAG2); }

struct Script {
  double t0 = 0; float hz = 10; uint32_t n = 0; bool land = false;
  std::vector<float> p; std::vector<uint8_t> c;
  V3 at(int i) const { i = std::clamp(i, 0, int(n) - 1); return {p[i * 3], p[i * 3 + 1], p[i * 3 + 2]}; }
  void eval(double t, V3 &x, V3 &v, V3 &a) const {
    double u = std::clamp((t - t0) * hz, 0.0, n - 1.0); int i = std::min(int(u), std::max(0, int(n) - 2)); double f = u - i;
    V3 p0 = at(i - 1), p1 = at(i), p2 = at(i + 1), p3 = at(i + 2), b = p2 - p0, c = p0 * 2 - p1 * 5 + p2 * 4 - p3, d = (p1 - p2) * 3 + p3 - p0;
    x = p1 + (b + (c + d * f) * f) * (0.5 * f);
    if (u >= n - 1.0) { v = a = V3::Zero; return; }
    v = (b + c * (2 * f) + d * (3 * f * f)) * (0.5 * hz);
    a = ((p2 - p1 * 2 + p0) * (1 - f) + (p3 - p2 * 2 + p1) * f) * (hz * hz);
  }
};

struct Drone {
  sim::Link link; std::string name;
  std::shared_ptr<Script> now, next;
  bool flying = false; double battery = 1, load = 0, lean = 0, mass = MASS, eff = 1;
  std::array<double, 4> thrust{};
  V3 pos, vel, ref, vhat, dist, windEst, wind, bias; Q4 rot; bool known = false;
  std::array<int, 3> led{-99, -99, -99};
};
}

class SwarmFlight : public sim::System, public sim::ISystemConfigure, public sim::ISystemPreUpdate {
  gz::transport::Node node; gz::transport::Node::Publisher telemetry, paint;
  std::mutex mtx; std::vector<std::pair<uint32_t, std::shared_ptr<Script>>> inbox; std::vector<std::string> cmds;
  std::vector<Drone> d; int count = 32; std::string prefix = "drone_", led = "led"; bool ready = false, adapt = true;
  std::mt19937 rng{7}; std::normal_distribution<double> gauss;
  double windTarget = 0, windNow = 0, windDir = 250, windDirNow = 250, turb = 0.15; V3 carried;
  struct Mode { V3 k, a; double ph; }; std::array<Mode, MODES> modes;
  double gustAmp = 0, gustT0 = -1e9, gustLen = 4, lastTel = -1, lastPaint = -1;

 public:
  void Configure(const sim::Entity &, const std::shared_ptr<const sdf::Element> &s, sim::EntityComponentManager &, sim::EventManager &) override {
    count = s->Get<int>("count", 32).first;
    std::uniform_real_distribution<double> U(0, 1);
    double norm = 0;
    for (int i = 0; i < MODES; ++i) {                  // eddies from 5 m to 150 m across; larger ones carry more energy
      double k = 2 * M_PI / (5 * std::pow(30.0, i / (MODES - 1.0))), amp = std::pow(k, -1.0 / 3), az = 2 * M_PI * U(rng), el = std::asin(0.9 * (2 * U(rng) - 1));
      V3 n(std::cos(el) * std::cos(az), std::cos(el) * std::sin(az), std::sin(el)), r(gauss(rng), gauss(rng), gauss(rng));
      r = (r - n * r.Dot(n)).Normalized(); modes[i] = {n * k, r * amp, 2 * M_PI * U(rng)}; norm += amp * amp / 6;
    }
    for (auto &m : modes) m.a /= std::sqrt(norm);      // unit variance per axis; scaled by the turbulence level later
    telemetry = node.Advertise<gz::msgs::Bytes>("/swarm/telemetry");
    paint = node.Advertise<gz::msgs::MaterialColor>("/world/" + s->Get<std::string>("world", "cmh_swarm").first + "/material_color");
    node.Subscribe("/swarm/script", &SwarmFlight::OnScript, this);
    node.Subscribe("/swarm/cmd", &SwarmFlight::OnCmd, this);
  }
  // little-endian: u32 drone, u32 samples, f64 start time, f32 hz, u32 land flag, f32 xyz[n], u8 rgb[n]
  void OnScript(const gz::msgs::Bytes &m) {
    const std::string &b = m.data(); if (b.size() < 24) return;
    uint32_t id, n, fl; auto s = std::make_shared<Script>();
    std::memcpy(&id, &b[0], 4); std::memcpy(&n, &b[4], 4); std::memcpy(&s->t0, &b[8], 8); std::memcpy(&s->hz, &b[16], 4); std::memcpy(&fl, &b[20], 4);
    if (n < 2 || n > 100000 || !(s->hz > 0) || b.size() != 24 + size_t(n) * 15) { gzerr << "SwarmFlight: bad script ignored\n"; return; }
    s->n = n; s->land = fl & 1; s->p.resize(n * 3); s->c.resize(n * 3);
    std::memcpy(s->p.data(), &b[24], n * 12); std::memcpy(s->c.data(), &b[24 + size_t(n) * 12], n * 3);
    for (float v : s->p) if (!std::isfinite(v)) { gzerr << "SwarmFlight: script with invalid numbers ignored\n"; return; }
    std::lock_guard<std::mutex> l(mtx); inbox.push_back({id, s});
  }
  void OnCmd(const gz::msgs::StringMsg &m) { std::lock_guard<std::mutex> l(mtx); cmds.push_back(m.data()); }

  static V3 heading(double from) { double a = from * M_PI / 180; return {-std::sin(a), -std::cos(a), 0}; }   // "from 270" blows towards +X
  V3 windAt(const V3 &p, double t) const {
    double prof = std::pow(std::max(p.Z(), 3.0) / 40.0, 0.2); V3 dir = heading(windDirNow), w = dir * (windNow * prof);
    double s = windNow * turb;
    if (s > 1e-3) { V3 q = p - carried, f; for (auto &m : modes) f += m.a * std::sin(m.k.Dot(q) + m.ph); w += V3(f.X(), f.Y(), f.Z() * 0.5) * s; }
    double g = t - gustT0 - (p.Dot(dir) + 40) / std::max(6.0, windNow + gustAmp * 0.5);                    // a front that sweeps across the show
    if (g > 0 && g < gustLen) w += dir * (gustAmp * 0.5 * (1 - std::cos(2 * M_PI * g / gustLen)));
    return w;
  }

  void PreUpdate(const sim::UpdateInfo &info, sim::EntityComponentManager &ecm) override {
    if (!ready) {
      sim::World w{sim::worldEntity(ecm)};
      for (int i = 0; i < count; ++i) {
        char nm[32]; std::snprintf(nm, sizeof nm, "%s%03d", prefix.c_str(), i);
        auto e = w.ModelByName(ecm, nm); if (e == sim::kNullEntity) { d.clear(); return; }
        Drone x; x.name = nm; x.link = sim::Link(sim::Model(e).LinkByName(ecm, "link")); x.link.EnableVelocityChecks(ecm, true);
        x.mass = MASS * (1 + 0.02 * gauss(rng)); x.eff = 1 + 0.02 * gauss(rng); d.push_back(x);        // no two drones are identical
      }
      ready = true; gzmsg << "SwarmFlight: " << count << " drones ready\n";
    }
    double t = std::chrono::duration<double>(info.simTime).count(), dt = std::chrono::duration<double>(info.dt).count();
    if (info.paused || dt <= 0) return;
    {
      std::lock_guard<std::mutex> l(mtx);
      for (auto &m : inbox) if (m.first < d.size()) d[m.first].next = m.second;
      inbox.clear();
      for (auto &c : cmds) {
        std::istringstream is(c); std::string k; is >> k;
        if (k == "wind") { double s, a, tb; if (is >> s >> a >> tb) { windTarget = std::clamp(s, 0.0, 25.0); windDir = a; turb = std::clamp(tb, 0.0, 0.5); } }
        else if (k == "gust") { double a, n; if (is >> a >> n) { gustAmp = std::clamp(a, 0.0, 15.0); gustLen = std::clamp(n, 1.0, 20.0); gustT0 = t; } }
        else if (k == "adapt") { int a; if (is >> a) adapt = a; }
      }
      cmds.clear();
    }
    windNow += (windTarget - windNow) * dt / 1.5;
    windDirNow += std::remainder(windDir - windDirNow, 360.0) * dt / 2; carried += heading(windDirNow) * (windNow * dt);
    for (auto &x : d) {
      auto p = x.link.WorldPose(ecm); auto v = x.link.WorldLinearVelocity(ecm);
      if (!p || !v) return;
      x.pos = p->Pos(); x.rot = p->Rot(); x.vel = *v;
    }
    for (auto &x : d) step(x, t, dt, ecm);
    if (t - lastTel >= 0.0399) { lastTel = t; sendTelemetry(t); }
    if (t - lastPaint >= 0.0999) { lastPaint = t; sendPaint(t); }
  }

  void step(Drone &x, double t, double dt, sim::EntityComponentManager &ecm) {
    if (x.next && t >= x.next->t0) { x.now = x.next; x.next.reset(); x.flying = true; }
    // real wind on this drone, including the downwash of any drone above it
    V3 w = windAt(x.pos, t);
    for (auto &o : d) if (&o != &x && o.flying) {
      V3 r = o.pos - x.pos; if (r.Z() < 0.3 || r.Z() > 12) continue;
      double h = std::hypot(r.X(), r.Y()), rad = 0.35 + 0.1 * r.Z(); if (h < 3 * rad) w.Z() -= 9 * std::min(1.0, 1.2 / r.Z()) * std::exp(-h * h / (rad * rad));
    }
    x.wind = w; V3 air = w - x.vel; double sp = air.Length(); V3 force = sp > 1e-6 ? air * (dragForce(sp) / sp) : V3::Zero;
    // what the drone believes
    x.bias += x.bias * (-dt / 20) + V3(gauss(rng), gauss(rng), 1.5 * gauss(rng)) * (0.012 * std::sqrt(2 * dt / 20));
    V3 pos = x.pos + x.bias, vel = x.vel + V3(gauss(rng), gauss(rng), gauss(rng)) * 0.02;
    auto wb = x.link.WorldAngularVelocity(ecm); V3 om = wb ? x.rot.RotateVectorReverse(*wb) : V3::Zero;
    V3 up = x.rot.RotateVector(V3::UnitZ);
    std::array<double, 4> cmd{};
    double sum = 0; for (double f : x.thrust) sum += f;
    if (x.now) {
      V3 v, a; x.now->eval(t, x.ref, v, a);
      if (x.now->land && t >= x.now->t0 + (x.now->n - 1) / x.now->hz) x.flying = false;               // landed: motors off
      if (x.battery <= 0) x.flying = false;
      if (x.flying) {
        // wind observer: whatever acceleration the motors do not explain must be the air pushing
        if (!x.known) { x.vhat = vel; x.dist = V3::Zero; x.known = true; }
        V3 e = vel - x.vhat; bool airborne = sum > 0.7 * MASS * G;
        x.vhat += (up * (sum / MASS) - V3(0, 0, G) + x.dist + e * L1) * dt; if (airborne) x.dist += e * (L2 * dt); else { x.vhat = vel; }
        double dl = x.dist.Length(); if (dl > 8) x.dist *= 8 / dl;
        V3 h(x.dist.X(), x.dist.Y(), 0); double hf = h.Length() * MASS; V3 we = vel + (hf > 1e-6 ? h.Normalized() * dragSpeed(hf) : V3::Zero); we.Z() = 0;
        x.windEst += (we - x.windEst) * (dt / 0.5);
        V3 acc = a + (x.ref - pos) * KP + (v - vel) * KV; if (adapt) acc -= x.dist;
        V3 f = (acc + V3(0, 0, G)) * MASS; f.Z(std::clamp(f.Z(), 0.3 * MASS * G, 4 * TMAX * 0.92));
        double hz = std::hypot(f.X(), f.Y()), lim = std::min(std::tan(MAX_LEAN) * f.Z(), std::sqrt(std::max(0.0, std::pow(4 * TMAX * 0.95, 2) - f.Z() * f.Z())));
        if (hz > lim) { f.X(f.X() * lim / hz); f.Y(f.Y() * lim / hz); }
        // attitude: point the thrust axis along f, nose south, then torques, then the four motors
        V3 z = f.Normalized(), y = z.Cross(V3(0, -1, 0)).Normalized(), xx = y.Cross(z);
        gz::math::Matrix3d Rd(xx.X(), y.X(), z.X(), xx.Y(), y.Y(), z.Y(), xx.Z(), y.Z(), z.Z());
        Q4 qe = x.rot.Inverse() * Q4(Rd); if (qe.W() < 0) qe = Q4(-qe.W(), -qe.X(), -qe.Y(), -qe.Z());
        V3 er(2 * qe.X(), 2 * qe.Y(), 2 * qe.Z());
        V3 tq(JX * (WN * WN * er.X() - 2 * ZETA * WN * om.X()), JX * (WN * WN * er.Y() - 2 * ZETA * WN * om.Y()), JZ * (9 * er.Z() - 5.4 * om.Z()));
        double T = std::clamp(f.Dot(up), 0.2 * MASS * G, 4 * TMAX), q = ARM * M_SQRT1_2;
        for (int i = 0; i < 4; ++i) {                  // motors at 45, 135, 225, 315 degrees
          double mx = (i == 0 || i == 3) ? 1 : -1, my = i < 2 ? 1 : -1, s = i % 2 ? 1 : -1;
          cmd[i] = std::clamp(T / 4 + tq.X() * my / (4 * q) - tq.Y() * mx / (4 * q) + tq.Z() * s / (4 * KM), 0.05 * TMAX, TMAX);
        }
        x.lean = std::acos(std::clamp(up.Z(), -1.0, 1.0));
      }
    } else x.ref = x.pos;
    if (!x.flying) { x.known = false; x.windEst = V3::Zero; x.dist = V3::Zero; x.lean = 0; }
    // motors and battery
    double T = 0, tx = 0, ty = 0, tz = 0, pw = 0, q = ARM * M_SQRT1_2, top = 0;
    for (int i = 0; i < 4; ++i) {
      x.thrust[i] += (cmd[i] - x.thrust[i]) * std::min(1.0, dt / MOTOR_LAG); double f = x.thrust[i] * x.eff, mx = (i == 0 || i == 3) ? 1 : -1, my = i < 2 ? 1 : -1, s = i % 2 ? 1 : -1;
      T += f; tx += f * my * q; ty -= f * mx * q; tz += f * s * KM; pw += std::pow(f, 1.5) / std::sqrt(2 * RHO * M_PI * 0.127 * 0.127) / 0.5; top = std::max(top, x.thrust[i] / TMAX);
    }
    x.load += (top - x.load) * std::min(1.0, dt / 0.3);
    if (x.flying) x.battery = std::max(0.0, x.battery - (pw + 6) * dt / 3600 / BATTERY_WH);
    if (T < 1e-3 && !x.flying) return;                 // parked: Gazebo's contact friction holds it
    // mass differs from the controller's nominal value: gravity on the extra mass shows up as an extra force
    force += up * T + V3(0, 0, -(x.mass - MASS) * G);
    x.link.AddWorldWrench(ecm, force, x.rot.RotateVector(V3(tx, ty, tz)));
  }

  // f64 time, u32 count, f32 mean wind xyz at 40 m, f32 adapt, then per drone 24 f32 (see swarm/link.py)
  void sendTelemetry(double t) {
    std::string b(28 + d.size() * 96, '\0'); uint32_t n = d.size(); V3 w = heading(windDirNow) * windNow; float h[4] = {float(w.X()), float(w.Y()), float(w.Z()), float(adapt)};
    std::memcpy(&b[0], &t, 8); std::memcpy(&b[8], &n, 4); std::memcpy(&b[12], h, 16); size_t o = 28;
    for (auto &x : d) {
      float f[24] = {float(x.pos.X()), float(x.pos.Y()), float(x.pos.Z()), float(x.vel.X()), float(x.vel.Y()), float(x.vel.Z()), float(x.rot.W()), float(x.rot.X()), float(x.rot.Y()), float(x.rot.Z()),
        float(x.ref.X()), float(x.ref.Y()), float(x.ref.Z()), float(x.windEst.X()), float(x.windEst.Y()), float(x.wind.X()), float(x.wind.Y()), float(x.wind.Z()),
        float(x.load), float(x.battery), float(x.lean), float(x.flying), float(x.now ? x.now->t0 : 0), 0};
      std::memcpy(&b[o], f, 96); o += 96;
    }
    gz::msgs::Bytes m; m.set_data(b); telemetry.Publish(m);
  }
  void sendPaint(double t) {
    if (!paint.HasConnections()) return;
    for (auto &x : d) {
      std::array<int, 3> c{70, 70, 76}; if (x.now) { int i = std::clamp(int((t - x.now->t0) * x.now->hz), 0, int(x.now->n) - 1); for (int k = 0; k < 3; ++k) c[k] = x.now->c[i * 3 + k]; }
      if (std::max({std::abs(c[0] - x.led[0]), std::abs(c[1] - x.led[1]), std::abs(c[2] - x.led[2])}) < 8) continue;
      x.led = c; gz::msgs::MaterialColor m; m.mutable_entity()->set_name(x.name + "::link::" + led);
      auto set = [&](gz::msgs::Color *q, double k) { q->set_r(k * std::pow(c[0] / 255., 1.6)); q->set_g(k * std::pow(c[1] / 255., 1.6)); q->set_b(k * std::pow(c[2] / 255., 1.6)); q->set_a(1); };
      set(m.mutable_ambient(), 0); set(m.mutable_diffuse(), 0); set(m.mutable_specular(), 0); set(m.mutable_emissive(), 1); paint.Publish(m);
    }
  }
};
GZ_ADD_PLUGIN(SwarmFlight, sim::System, SwarmFlight::ISystemConfigure, SwarmFlight::ISystemPreUpdate)
