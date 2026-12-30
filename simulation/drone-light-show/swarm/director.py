"""The director: turns a sentence into tool calls, looks at each result, and tries again when a check fails.

This is a small rule-based stand-in, so the demo runs offline with no key. It only ever uses the tools in server.py,
so Sarvam Code, or the Icarus agent loop, can take its place through the /mcp address without changing anything below it.
"""
import re
from shapes import SHAPES, COLOURS
WORDS = {'cube': r'cube|box|ghan|क्यूब|ಘನ', 'sphere': r'sphere|globe|ball|gola|गोला|ಗೋಳ', 'pyramid': r'pyramid|पिरामिड|ಪಿರಮಿಡ್', 'heart': r'heart|dil|दिल|ಹೃದಯ', 'star': r'star|taara|tara|तारा|ನಕ್ಷತ್ರ', 'chakra': r'chakra|wheel|चक्र|ಚಕ್ರ', 'helix': r'helix|dna|spiral', 'ring': r'ring|circle|halo|challa', 'wave': r'wave|lehar|लहर|ಅಲೆ'}
SPIN = r'\bspin|rotat|turn(ing)? (it|slowly)|ghum|ghoom|घुमा|घूम|ತಿರುಗ'
STOP = r'^\s*(stop|ruko|ruk jao|bas|hold|freeze|रुको|बस|ನಿಲ್ಲಿ|ನಿಲ್ಲಿಸಿ?)\b|\b(stop|ruko|hold) (now|everything|position)\b'
HOME = r'\bland\b|come (home|back|down)|bring (them|it|the drones|everyone) (home|back|down)|utar|wapas|neeche|उतर|वापस|ಇಳಿ'
GO = r'\b(resume|continue|carry on|chalu|aage)\b'
def number(pat, t): m = re.search(pat, t); return float(m.group(1)) if m else None
class Director:
    def __init__(s, call, say): s.call, s.say = call, say
    def handle(s, text):
        t = text.lower()
        if re.search(STOP, t): return s.stop()
        if re.search(GO, t): r = s.call('resume'); return s.say('Carrying on.' if r.get('resumed') else r.get('note', r.get('error')))
        if re.search(HOME, t): return s.home()
        w = re.search(r'(wind|hawa|हवा)', t)
        if w:
            v = number(r'(\d+(?:\.\d+)?)', t)
            if v is not None or re.search(r'no wind|calm|band|off', t): v = v if v is not None else 0; s.call('set_wind', speed_mps=v); return s.say(f'Simulated wind set to {v:g} metres a second.')
        names = [n for n, p in WORDS.items() if re.search(rf'(?<![a-z])({p})', t)]
        if len(names) > 1: names.sort(key=lambda n: re.search(rf'(?<![a-z])({WORDS[n]})', t).start())
        if names: return s.form(names[0], t, more=names[1:])
        if re.search(r'status|how are|battery|ready|kaise', t):
            r = s.call('swarm_status'); return s.say(r['error'] if 'error' in r else f"{r['drones']} drones, {r['flying']} flying, lowest battery {r['battery_min']}%. {r['state']}.")
        s.say('I can make a '+', '.join(SHAPES)+'. I can also spin it, change its colour, size or height, stop, or bring the drones home.')
    def stop(s): r = s.call('hold_position'); s.say('All drones are holding.' if r.get('holding') else r.get('note', r.get('error', '')))
    def home(s):
        r = s.call('plan_land')
        if 'error' in r: return s.say(r['error']+'.')
        c = s.call('check_plan', plan=r['plan'])
        if not c.get('ok'): return s.say('The landing plan failed its check: '+'; '.join(c.get('problems', [c.get('error', '')]))+'.')
        f = s.call('fly_plan', plan=r['plan']); s.say(f['error']+'.' if 'error' in f else 'Bringing everyone home.')
    def form(s, shape, t, more=()):
        st = s.call('swarm_status')
        if 'error' in st: return s.say(st['error']+'.')
        a = dict(shape=shape); v = number(r'(\d+(?:\.\d+)?)\s*(?:m\b|met(?:re|er)s?)\s*(?:wide|big|cube|sides?|across|bada)', t) or number(r'(?:size|edge|sides? of)\s*(\d+(?:\.\d+)?)', t)
        if v: a['size_m'] = v
        h = number(r'(\d+(?:\.\d+)?)\s*(?:m\b|met(?:re|er)s?)\s*(?:high|up|above|upar|oonch)', t) or number(r'(?:height|at)\s*(\d+(?:\.\d+)?)\s*m', t)
        if h: a['height_m'] = h
        if re.search(SPIN, t) and shape != 'wave': a['spin_period_s'] = number(r'(\d+)\s*s(?:ec)', t) or (12. if re.search(r'fast|tez', t) else 20.)
        c = [k for k in COLOURS if re.search(rf'\b{k}\b', t)]; c.sort(key=lambda k: t.index(k))
        if re.search(r'tricolou?r|tiranga|तिरंगा', t): c = ['saffron', 'white', 'green']
        if c: a['colours'] = c
        for k in range(6):
            p = s.call('plan_formation', **a)
            if 'error' in p: return s.say(p['error']+'.')
            r = s.call('check_plan', plan=p['plan'])
            if r.get('ok'): break
            why = ' '.join(r.get('problems', [r.get('error', '')])); d = SHAPES[shape][1]                                  # read the reason and change the plan
            if 'gap' in why: a['size_m'] = round((a.get('size_m') or d)*1.1, 1)
            elif re.search('speed|climbs|descends|acceleration', why) and a.get('spin_period_s'): a['spin_period_s'] = round(a['spin_period_s']*1.5)
            elif 'below' in why: a['height_m'] = (a.get('height_m') or 47)+5 if (a.get('height_m') or 47) < 60 else 47; a['size_m'] = round((a.get('size_m') or d)*(.85 if k else 1), 1)
            elif 'show area' in why: a['size_m'] = round((a.get('size_m') or d)*.75, 1); a['height_m'] = min(a.get('height_m') or 47, 50)
            else: return s.say('I can\'t fly that: '+why+'.')
        else: return s.say('I could not find a safe way to fly that. Last problem: '+why+'.')
        f = s.call('fly_plan', plan=p['plan'])
        if 'error' in f: return s.say(f['error']+'.')
        extra = f" It turns once every {a['spin_period_s']:.0f} seconds." if a.get('spin_period_s') else ''
        s.say(f"Making a {shape} with {st['drones']} drones. It will be ready in about {p['ready_in_s']:.0f} seconds.{extra}"+(f' I changed the plan {k} time{"s" if k > 1 else ""} to pass the safety check.' if k else '')+(f' Ask me for the {more[0]} next.' if more else ''))
