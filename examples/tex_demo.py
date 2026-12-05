"""Optional example: needs a LaTeX install (MathTex). Not part of CI."""
from manim import *


class Formula(Scene):
    def construct(self):
        eq = MathTex(r"e^{i\pi} + 1 = 0", font_size=96)
        self.play(Write(eq))
        self.wait(1)
