from manim import *

# Deterministic config for the benchmark render
config.pixel_width = 1280
config.pixel_height = 720
config.frame_rate = 30
config.background_color = "#0f1724"


class ManimBench(Scene):
    """3s 1280x720@30 infographic/explainer benchmark scene."""

    def construct(self):
        # Animated title
        title = Text("Manim Explainer Benchmark", font_size=52, color=WHITE)
        title.to_edge(UP, buff=0.6)
        subtitle = Text("Deterministic 3s infographic", font_size=28, color=GRAY_B)
        subtitle.next_to(title, DOWN, buff=0.2)

        self.play(FadeIn(title, shift=DOWN * 0.2), FadeIn(subtitle, shift=DOWN * 0.2), run_time=0.4)

        # 3 bars growing
        axes_origin = LEFT * 4.2 + DOWN * 2.4
        baseline = Line(axes_origin, axes_origin + RIGHT * 4.8, color=GRAY_C, stroke_width=2)
        labels = ["A", "B", "C"]
        values = [1.6, 2.6, 2.0]
        colors = [TEAL_C, YELLOW_C, RED_C]
        bars = VGroup()
        bar_labels = VGroup()
        bar_width = 0.8
        gap = 0.7
        for i, (label, val, color) in enumerate(zip(labels, values, colors)):
            x = axes_origin[0] + 0.7 + i * (bar_width + gap)
            bar = Rectangle(
                width=bar_width,
                height=val,
                fill_color=color,
                fill_opacity=0.9,
                stroke_color=WHITE,
                stroke_width=1,
            )
            bar.move_to([x + bar_width / 2, axes_origin[1] + val / 2, 0])
            text = Text(label, font_size=28, color=WHITE).next_to(bar, DOWN, buff=0.15)
            bars.add(bar)
            bar_labels.add(text)

        self.play(Create(baseline), run_time=0.1)
        self.play(
            LaggedStart(*[GrowFromEdge(bar, DOWN) for bar in bars], lag_ratio=0.15),
            FadeIn(bar_labels),
            run_time=0.8,
        )

        # Moving dot/line
        line_start = RIGHT * 0.3 + DOWN * 0.5
        line_end = RIGHT * 5.4 + UP * 1.8
        trend_line = Line(line_start, line_end, color=BLUE_B, stroke_width=4)
        dot = Dot(line_start, radius=0.1, color=YELLOW_A)
        dot.set_z_index(2)
        trail = TracedPath(dot.get_center, stroke_color=YELLOW_B, stroke_width=2, dissipating_time=0.4)

        self.add(trail)
        self.play(Create(trend_line), FadeIn(dot), run_time=0.2)
        self.play(MoveAlongPath(dot, trend_line), run_time=0.6, rate_func=smooth)

        # Hold briefly, then fade transition
        self.wait(0.2)
        self.play(
            *[FadeOut(mob) for mob in [title, subtitle, baseline, bars, bar_labels, trend_line, dot, trail]],
            run_time=0.7,
        )
