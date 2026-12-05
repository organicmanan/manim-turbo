"""Benchmark project: a 6-scene maths derivation, heavy on MathTex (needs LaTeX).

Equations written term by term, TransformMatchingTex steps, a matrix, a plot with numbered axes.
bench/run.py --file bench/derivation.py renders it with stock Manim and with manim-turbo and compares.
"""
from manim import *


class M1_Quadratic(Scene):
    def construct(self):
        lines = [r"ax^2 + bx + c = 0", r"x^2 + \frac{b}{a}x + \frac{c}{a} = 0",
                 r"\left(x + \frac{b}{2a}\right)^2 = \frac{b^2 - 4ac}{4a^2}",
                 r"x + \frac{b}{2a} = \pm\frac{\sqrt{b^2 - 4ac}}{2a}", r"x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}"]
        eqs = VGroup(*[MathTex(l, font_size=44) for l in lines]).arrange(DOWN, buff=0.35)
        for e in eqs:
            self.play(Write(e), run_time=1.2)
            self.wait(1.5)
        self.play(Create(SurroundingRectangle(eqs[-1], color=YELLOW)))
        self.wait(2)


class M2_Sum(Scene):
    def construct(self):
        a = MathTex(r"\sum_{k=1}^{n} k", "=", r"1 + 2 + \cdots + n", font_size=52)
        b = MathTex(r"\sum_{k=1}^{n} k", "=", r"\frac{n(n+1)}{2}", font_size=52)
        self.play(Write(a))
        self.wait(2)
        self.play(TransformMatchingTex(a, b))
        self.wait(2)
        for n in (4, 10, 100):
            v = MathTex(rf"n = {n}: \quad \frac{{{n}\cdot{n + 1}}}{{2}} = {n * (n + 1) // 2}", font_size=40).next_to(b, DOWN, buff=0.6)
            self.play(FadeIn(v, shift=UP * 0.2))
            self.wait(1.5)
            self.play(FadeOut(v))
        self.wait(1)


class M3_Matrix(Scene):
    def construct(self):
        A = Matrix([[2, 1], [1, 3]])
        x = Matrix([["x_1"], ["x_2"]])
        eq = VGroup(A, x, MathTex("="), Matrix([[5], [10]])).arrange(RIGHT)
        self.play(Write(eq))
        self.wait(2)
        det = MathTex(r"\det A = 2\cdot 3 - 1\cdot 1 = 5", font_size=44).next_to(eq, DOWN, buff=0.7)
        self.play(Write(det))
        self.wait(2)
        sol = MathTex(r"x_1 = 1, \quad x_2 = 3", font_size=48, color=YELLOW).next_to(det, DOWN, buff=0.5)
        self.play(Write(sol))
        self.wait(3)


class M4_Plot(Scene):
    def construct(self):
        ax = Axes(x_range=[-3, 3, 1], y_range=[-1, 9, 2], x_length=8, y_length=5).add_coordinates()
        f = ax.plot(lambda t: t ** 2, color=BLUE)
        lab = ax.get_graph_label(f, r"f(x) = x^2", x_val=2.2)
        self.play(Create(ax), run_time=2)
        self.play(Create(f), Write(lab), run_time=2)
        x = ValueTracker(-2.5)
        tangent = always_redraw(lambda: ax.plot(lambda t: 2 * x.get_value() * (t - x.get_value()) + x.get_value() ** 2,
                                                x_range=[x.get_value() - 1, x.get_value() + 1], color=YELLOW))
        slope = always_redraw(lambda: MathTex(rf"f'(x) = {2 * x.get_value():.1f}", font_size=36).to_corner(UR))
        self.add(tangent, slope)
        self.play(x.animate.set_value(2.5), run_time=6, rate_func=linear)
        self.wait(2)


class M5_Integral(Scene):
    def construct(self):
        steps = [r"\int_0^1 x^2\,dx", r"= \left[\frac{x^3}{3}\right]_0^1", r"= \frac{1}{3} - 0", r"= \frac{1}{3}"]
        eqs = VGroup(*[MathTex(s, font_size=56) for s in steps]).arrange(RIGHT, buff=0.3)
        for e in eqs:
            self.play(Write(e))
            self.wait(1.5)
        self.wait(2)


class M6_Answer(Scene):
    def construct(self):
        ans = MathTex(r"e^{i\pi} + 1 = 0", font_size=96)
        version = Text("Version A", font_size=22, color=GRAY).to_corner(DR)  # bench/run.py edits this line
        self.play(Write(ans), run_time=2)
        self.add(version)
        self.wait(4)
