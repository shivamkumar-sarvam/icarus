"""The wire between the coordinator and the drones in Gazebo: flight scripts out, telemetry in."""
import importlib, struct, threading, time
import numpy as np
F = 24
class Telemetry:
    def __init__(s, b):
        s.t, n = struct.unpack_from('<dI', b, 0); s.wind = np.frombuffer(b, '<f4', 3, 12); s.adapt = struct.unpack_from('<f', b, 24)[0] > .5
        a = np.frombuffer(b, '<f4', n*F, 28).reshape(n, F)
        s.pos, s.vel, s.quat, s.ref, s.wind_est, s.wind_true = a[:, 0:3], a[:, 3:6], a[:, 6:10], a[:, 10:13], a[:, 13:15], a[:, 15:18]
        s.load, s.battery, s.lean, s.flying = a[:, 18], a[:, 19], a[:, 20], a[:, 21] > .5
def pack_script(i, t0, hz, xyz, rgb, land):
    n = len(xyz); return struct.pack('<IIdfI', i, n, t0, hz, int(land)) + np.asarray(xyz, '<f4').tobytes() + np.asarray(rgb, 'u1').tobytes()
class GazeboLink:
    def __init__(s, on_telemetry):
        s.T = importlib.import_module('gz.transport13'); s.B = importlib.import_module('gz.msgs10.bytes_pb2').Bytes; s.S = importlib.import_module('gz.msgs10.stringmsg_pb2').StringMsg
        s.node = s.T.Node(); s.scripts = s.node.advertise('/swarm/script', s.B); s.cmds = s.node.advertise('/swarm/cmd', s.S)
        s.node.subscribe(s.B, '/swarm/telemetry', lambda m: on_telemetry(Telemetry(m.data)))
    def script(s, i, t0, hz, xyz, rgb, land=False): m = s.B(); m.data = pack_script(i, t0, hz, xyz, rgb, land); s.scripts.publish(m)
    def cmd(s, text): m = s.S(); m.data = text; s.cmds.publish(m)
