"""Benchmark project: an 8-scene explainer of the kind people actually render.

Text-heavy, a lot of held frames, transforms, a plot and a moving dot. No LaTeX, so it runs on any
machine and in CI. bench/run.py renders it with stock Manim and with manim-turbo and compares.
"""
from manim import *

import numpy as np


def title(text):
    return Text(text, font_size=40, weight=BOLD).to_edge(UP, buff=0.5)


class S1_Question(Scene):
    def construct(self):
        q = title("How fast does a rumour spread?")
        self.play(Write(q))
        people = VGroup(*[Dot(radius=0.12) for _ in range(60)]).arrange_in_grid(6, 10, buff=0.45)
        self.play(LaggedStartMap(FadeIn, people, lag_ratio=0.02))
        self.wait(2)
        people[0].set_color(RED)
        label = Text("day 0: one person knows", font_size=28).next_to(people, DOWN)
        self.play(FadeIn(label), Flash(people[0]))
        self.wait(3)


class S2_Doubling(Scene):
    def construct(self):
        self.add(title("Each day, everyone who knows tells one more"))
        people = VGroup(*[Dot(radius=0.12) for _ in range(64)]).arrange_in_grid(8, 8, buff=0.4).shift(LEFT * 2)
        self.add(people)
        counter = Text("day 0 : 1", font_size=34).to_edge(RIGHT, buff=1.2)
        self.add(counter)
        known = 1
        for day in range(1, 7):
            new = min(known * 2, 64)
            self.play(*[people[i].animate.set_color(RED) for i in range(known, new)],
                      Transform(counter, Text(f"day {day} : {new}", font_size=34).move_to(counter)), run_time=0.8)
            self.wait(1.2)
            known = new
        self.wait(2)


class S3_Table(Scene):
    def construct(self):
        self.add(title("Write the counts down"))
        rows = VGroup(*[Text(f"day {d}      {2 ** d:>3} people", font_size=30) for d in range(7)])
        rows.arrange(DOWN, aligned_edge=LEFT, buff=0.28)
        for r in rows:
            self.play(FadeIn(r, shift=RIGHT * 0.3), run_time=0.5)
            self.wait(0.8)
        box = SurroundingRectangle(rows[-1], color=YELLOW)
        self.play(Create(box))
        self.wait(3)


class S4_Plot(Scene):
    def construct(self):
        self.add(title("Plot it: the curve bends up"))
        ax = Axes(x_range=[0, 6, 1], y_range=[0, 70, 10], x_length=8, y_length=4.5).shift(DOWN * 0.4)
        self.play(Create(ax), run_time=1.5)
        pts = [ax.c2p(d, 2 ** d) for d in range(7)]
        dots = VGroup(*[Dot(p, color=RED) for p in pts])
        self.play(LaggedStartMap(GrowFromCenter, dots, lag_ratio=0.2))
        curve = ax.plot(lambda x: 2 ** x, x_range=[0, 6], color=YELLOW)
        self.play(Create(curve), run_time=2)
        self.wait(3)


class S5_Tracker(Scene):
    def construct(self):
        self.add(title("Follow one moment along the curve"))
        ax = Axes(x_range=[0, 6, 1], y_range=[0, 70, 10], x_length=8, y_length=4.5).shift(DOWN * 0.4)
        curve = ax.plot(lambda x: 2 ** x, x_range=[0, 6], color=YELLOW)
        self.add(ax, curve)
        t = ValueTracker(0)
        dot = always_redraw(lambda: Dot(ax.c2p(t.get_value(), 2 ** t.get_value()), color=RED))
        read = always_redraw(lambda: Text(f"{2 ** t.get_value():5.1f} people", font_size=28)
                             .next_to(ax, RIGHT, buff=0.2).shift(UP))
        self.add(dot, read)
        self.play(t.animate.set_value(6), run_time=6, rate_func=linear)
        self.wait(2)


class S6_Compare(Scene):
    def construct(self):
        self.add(title("Adding versus doubling"))
        ax = Axes(x_range=[0, 6, 1], y_range=[0, 70, 10], x_length=8, y_length=4.5).shift(DOWN * 0.4)
        doubling = ax.plot(lambda x: 2 ** x, x_range=[0, 6], color=YELLOW)
        adding = ax.plot(lambda x: 1 + 10 * x, x_range=[0, 6], color=BLUE)
        self.add(ax)
        self.play(Create(adding), run_time=1.5)
        self.play(Create(doubling), run_time=1.5)
        a = Text("+10 a day", font_size=26, color=BLUE).next_to(ax.c2p(6, 61), RIGHT)
        d = Text("x2 a day", font_size=26, color=YELLOW).next_to(ax.c2p(5.5, 45), LEFT)
        self.play(FadeIn(a), FadeIn(d))
        self.wait(3)
        cross = Dot(ax.c2p(5.1, 52), color=WHITE)
        self.play(Flash(cross), FadeIn(cross))
        self.wait(3)


class S7_Morph(Scene):
    def construct(self):
        self.add(title("Same idea, any growth that feeds on itself"))
        shapes = [Circle(radius=1.2, color=RED, fill_opacity=0.6), Square(2.2, color=BLUE, fill_opacity=0.6),
                  RegularPolygon(6, color=GREEN, fill_opacity=0.6).scale(1.3), Star(color=YELLOW, fill_opacity=0.6).scale(1.4)]
        words = ["rumours", "savings", "bacteria", "chain letters"]
        cur, lab = shapes[0], Text(words[0], font_size=34).shift(DOWN * 2.3)
        self.play(DrawBorderThenFill(cur), FadeIn(lab))
        for s, w in zip(shapes[1:], words[1:]):
            self.wait(1.5)
            self.play(Transform(cur, s), Transform(lab, Text(w, font_size=34).shift(DOWN * 2.3)))
        self.wait(3)


class S8_Answer(Scene):
    def construct(self):
        self.add(title("Answer"))
        ans = Text("Day 6: all 64 people know.", font_size=44)
        version = Text("Version A", font_size=22, color=GRAY).to_corner(DR)  # bench/run.py edits this line
        self.play(Write(ans))
        self.play(Create(SurroundingRectangle(ans, color=YELLOW)))
        self.add(version)
        self.wait(4)
