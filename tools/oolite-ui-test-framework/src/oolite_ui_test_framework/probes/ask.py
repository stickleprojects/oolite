"""Asks the user y/n questions for whatever is still unknown (interactive, host mode)."""


from .common import Obs, Plugin, Probe



QUESTIONS = {"framed": "Does the game window have a title bar / frame?",
             "focused": "Do keys respond (press an arrow key or Space: does the game react)?",
             "centred": "Is the window centred on the screen?"}



class AskProbe(Probe):
    """Asks y/n for what is still unknown. `ask(question)` -> 'y' | 'n' | None (skip); default reads /dev/tty; no_prompt -> never asks."""
    name = "ask"

    def __init__(self, ask=None, no_prompt=False):
        self.ask = ask or self._tty; self.no_prompt = no_prompt

    @staticmethod
    def _tty(q):
        try: tty = open("/dev/tty", "r+")
        except OSError: return None
        while True:
            tty.write("%s [y/n/s=skip] " % q); tty.flush()
            a = tty.readline().strip().lower()
            if a in ("y", "yes"): return "y"
            if a in ("n", "no"): return "n"
            if a in ("s", ""): return None

    def observe(self, missing=None):
        o = Obs()
        if self.no_prompt: return o
        for f in missing or ():
            if f in QUESTIONS:
                a = self.ask(QUESTIONS[f])
                if a: setattr(o, f, 1 if a == "y" else 0); o.asked[f] = a; o.source = "user"
        return o


PLUGIN = Plugin(name="ask", make_probe=lambda env, backend, **kw: AskProbe(**kw))
