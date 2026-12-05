"""Three small scenes for the smoke test. Text and shapes only: no LaTeX needed."""
from manim import *


class Shapes(Scene):
    def construct(self):
        square = Square(color=BLUE, fill_opacity=0.5)
        circle = Circle(color=RED, fill_opacity=0.5).next_to(square, RIGHT)
        self.play(Create(square), Create(circle))
        self.wait(0.5)
        self.play(square.animate.rotate(PI / 4), circle.animate.scale(0.5))
        self.wait(0.5)


class Words(Scene):
    def construct(self):
        title = Text("manim-turbo", font_size=72)
        sub = Text("parallel, incremental, frame-identical", font_size=32).next_to(title, DOWN)
        self.play(Write(title))
        self.play(FadeIn(sub, shift=UP))
        self.wait(1)


class Morph(Scene):
    def construct(self):
        star = Star(color=YELLOW, fill_opacity=0.8)
        hexagon = RegularPolygon(6, color=GREEN, fill_opacity=0.8)
        label = Text("Transform", font_size=36).to_edge(UP)
        self.add(label)
        self.play(DrawBorderThenFill(star))
        self.play(Transform(star, hexagon))
        self.wait(0.5)
