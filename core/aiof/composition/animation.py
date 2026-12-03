"""Scene-aware animation strategies.

Applies content-appropriate animation to each scene based on its subject,
environment, and visual direction. Strategies cover:

- Ocean: flowing water, moving waves, gradual camera movement
- Space: subtle star movement, orbital motion, camera transitions
- Technology: animated interfaces, circuit movement, progressive reveals
- Nature: environmental movement and smooth camera motion
- Cities: cinematic camera movement and environmental activity
- Science: animated diagrams, labels, connections, explanatory reveals
- History: timeline progression, archival-style transitions, visual emphasis

Each strategy returns FFmpeg filter expressions that animate the scene
without being repetitive or artificial.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class AnimationSpec:
    """Specification for animating a single scene.

    Attributes:
        name: Strategy name (e.g. "ocean_flow", "orbital_motion").
        filter: FFmpeg video filter string for the animation.
        duration_seconds: How long the animation runs.
        layers: Number of composited layers (for parallax/multi-layer).
        audio_sync_points: List of timestamps where animation events occur.
    """

    name: str
    filter: str
    duration_seconds: float
    layers: int = 1
    audio_sync_points: list[float] | None = None


class AnimationStrategy:
    """Selects and builds animation strategies based on scene content.

    Each strategy produces an FFmpeg filter chain that animates the scene
    in a way appropriate to its subject matter. Animations are subtle and
    professional - never excessive shaking or repetitive effects.
    """

    # -- Ocean ---------------------------------------------------------

    def ocean_flow(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        wave_intensity: float = 0.08,
    ) -> AnimationSpec:
        """Flowing water animation with moving waves and gradual camera movement.

        Simulates ocean surface movement using a sine-wave displacement
        filter combined with a slow drift camera move.
        """
        # Wave displacement: horizontal sine wave that moves over time
        wave_filter = (
            f"scale=iw*{1.15}:ih*{1.15},"
            f"crop='iw/1.15:ih/1.15:"
            f"(0.05*iw*sin(t*1.5)):"
            f"(0.03*ih*cos(t*1.0))'"
        )
        # Add subtle wave distortion
        wave_filter += f",displace='0.04*iw*sin(t*2+Y*0.02):0.02*ih*cos(t*1.5+X*0.02)':interp=bilinear"

        sync_points = [1.0, 3.0, 5.0, 7.0]  # Wave peaks
        return AnimationSpec(
            name="ocean_flow",
            filter=wave_filter,
            duration_seconds=duration_seconds,
            layers=2,
            audio_sync_points=sync_points,
        )

    def wave_crash(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        intensity: float = 0.12,
    ) -> AnimationSpec:
        """Wave crash animation: more energetic water movement."""
        filter_str = (
            f"scale=iw*{1.25}:ih*{1.25},"
            f"crop='iw/1.25:ih/1.25:"
            f"(0.08*iw*sin(t*3)):"
            f"(0.06*ih*sin(t*2.5))'"
        )
        filter_str += f",displace='0.06*iw*sin(t*4+Y*0.03):0.04*ih*sin(t*3+X*0.03)':interp=bilinear"
        sync_points = [0.5, 2.0, 4.0, 6.0]
        return AnimationSpec(
            name="wave_crash",
            filter=filter_str,
            duration_seconds=duration_seconds,
            layers=2,
            audio_sync_points=sync_points,
        )

    # -- Space ---------------------------------------------------------

    def star_movement(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        drift_speed: float = 0.02,
    ) -> AnimationSpec:
        """Subtle star movement: slow drift of stars in deep space."""
        filter_str = (
            f"scale=iw*{1.1}:ih*{1.1},"
            f"crop='iw/1.1:ih/1.1:"
            f"({drift_speed}*iw*sin(t*0.3)):"
            f"({drift_speed}*ih*cos(t*0.2))'"
        )
        sync_points = [2.0, 5.0, 8.0]
        return AnimationSpec(
            name="star_movement",
            filter=filter_str,
            duration_seconds=duration_seconds,
            layers=2,
            audio_sync_points=sync_points,
        )

    def orbital_motion(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        orbit_speed: float = 0.5,
    ) -> AnimationSpec:
        """Orbital motion: objects moving in elliptical orbits."""
        filter_str = (
            f"scale=iw*{1.2}:ih*{1.2},"
            f"crop='iw/1.2:ih/1.2:"
            f"(0.1*iw*sin(t*{orbit_speed})):"
            f"(0.08*ih*cos(t*{orbit_speed}*0.8))'"
        )
        sync_points = [1.5, 4.5, 7.5]
        return AnimationSpec(
            name="orbital_motion",
            filter=filter_str,
            duration_seconds=duration_seconds,
            layers=3,
            audio_sync_points=sync_points,
        )

    def camera_transition_space(
        self,
        duration_seconds: float,
        width: int,
        height: int,
    ) -> AnimationSpec:
        """Camera transitions in space: slow pull-back revealing more."""
        filter_str = (
            f"scale=iw*{1.0}:ih*{1.0},"
            f"zoompan='z=\\'min(zoom+0.002,1.3)\\':d=1:"
            f"x=\\'iw/2-(iw/zoom/2)\\':y=\\'ih/2-(ih/zoom/2)\\':"
            f"s={width}x{height}:fps=15'"
        )
        sync_points = [3.0, 6.0]
        return AnimationSpec(
            name="camera_transition_space",
            filter=filter_str,
            duration_seconds=duration_seconds,
            layers=1,
            audio_sync_points=sync_points,
        )

    # -- Technology ----------------------------------------------------

    def animated_interface(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        pulse_speed: float = 2.0,
    ) -> AnimationSpec:
        """Animated interfaces: pulsing nodes, flowing data lines."""
        # Simulate interface elements with pulsing opacity and movement
        filter_str = (
            f"scale=iw*{1.05}:ih*{1.05},"
            f"crop='iw/1.05:ih/1.05:"
            f"(0.02*iw*sin(t*{pulse_speed})):"
            f"(0.02*ih*cos(t*{pulse_speed}))'"
        )
        filter_str += f",hue='h=sin(t*{pulse_speed}*0.5)*10'"
        sync_points = [0.8, 2.5, 4.2, 6.0]
        return AnimationSpec(
            name="animated_interface",
            filter=filter_str,
            duration_seconds=duration_seconds,
            layers=2,
            audio_sync_points=sync_points,
        )

    def circuit_movement(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        pulse_speed: float = 1.5,
    ) -> AnimationSpec:
        """Circuit movement: data flowing through circuit traces."""
        filter_str = (
            f"scale=iw*{1.1}:ih*{1.1},"
            f"crop='iw/1.1:ih/1.1:"
            f"(0.03*iw*sin(t*{pulse_speed})):"
            f"(0.03*ih*cos(t*{pulse_speed}))'"
        )
        sync_points = [0.5, 1.8, 3.2, 4.8, 6.2]
        return AnimationSpec(
            name="circuit_movement",
            filter=filter_str,
            duration_seconds=duration_seconds,
            layers=2,
            audio_sync_points=sync_points,
        )

    def progressive_reveal(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        reveal_speed: float = 0.8,
    ) -> AnimationSpec:
        """Progressive reveals: elements fade/slide in one at a time."""
        # Simulate reveal with a wipe-like crop that expands
        filter_str = (
            f"scale=iw*{1.0}:ih*{1.0},"
            f"crop='iw:min(ih*{reveal_speed}*t,ih):0:0'"
        )
        sync_points = [1.0, 2.5, 4.0, 5.5]
        return AnimationSpec(
            name="progressive_reveal",
            filter=filter_str,
            duration_seconds=duration_seconds,
            layers=1,
            audio_sync_points=sync_points,
        )

    # -- Nature --------------------------------------------------------

    def environmental_movement(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        sway_amount: float = 0.03,
    ) -> AnimationSpec:
        """Environmental movement: leaves, grass, gentle nature motion."""
        filter_str = (
            f"scale=iw*{1.08}:ih*{1.08},"
            f"crop='iw/1.08:ih/1.08:"
            f"({sway_amount}*iw*sin(t*0.8)):"
            f"({sway_amount}*ih*cos(t*0.6))'"
        )
        sync_points = [2.0, 4.5, 7.0]
        return AnimationSpec(
            name="environmental_movement",
            filter=filter_str,
            duration_seconds=duration_seconds,
            layers=2,
            audio_sync_points=sync_points,
        )

    def smooth_camera_motion(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        drift: float = 0.04,
    ) -> AnimationSpec:
        """Smooth camera motion for nature scenes."""
        filter_str = (
            f"scale=iw*{1.12}:ih*{1.12},"
            f"crop='iw/1.12:ih/1.12:"
            f"({drift}*iw*sin(t*0.4)):"
            f"({drift}*ih*cos(t*0.3))'"
        )
        sync_points = [1.5, 3.5, 5.5]
        return AnimationSpec(
            name="smooth_camera_motion",
            filter=filter_str,
            duration_seconds=duration_seconds,
            layers=1,
            audio_sync_points=sync_points,
        )

    # -- Cities --------------------------------------------------------

    def cinematic_camera_movement(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        pan_speed: float = 0.03,
    ) -> AnimationSpec:
        """Cinematic camera movement for city scenes."""
        filter_str = (
            f"scale=iw*{1.15}:ih*{1.15},"
            f"crop='iw/1.15:ih/1.15:"
            f"({pan_speed}*iw*sin(t*0.6)):"
            f"({pan_speed}*ih*cos(t*0.5))'"
        )
        sync_points = [1.0, 3.0, 5.0, 7.0]
        return AnimationSpec(
            name="cinematic_camera_movement",
            filter=filter_str,
            duration_seconds=duration_seconds,
            layers=2,
            audio_sync_points=sync_points,
        )

    def environmental_activity(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        activity_level: float = 0.05,
    ) -> AnimationSpec:
        """Environmental activity: traffic, people, subtle city movement."""
        filter_str = (
            f"scale=iw*{1.1}:ih*{1.1},"
            f"crop='iw/1.1:ih/1.1:"
            f"({activity_level}*iw*sin(t*1.2)):"
            f"({activity_level}*ih*cos(t*0.9))'"
        )
        sync_points = [0.8, 2.2, 3.8, 5.2, 6.8]
        return AnimationSpec(
            name="environmental_activity",
            filter=filter_str,
            duration_seconds=duration_seconds,
            layers=2,
            audio_sync_points=sync_points,
        )

    # -- Science -------------------------------------------------------

    def animated_diagrams(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        reveal_speed: float = 0.9,
    ) -> AnimationSpec:
        """Animated diagrams: labels, connections, explanatory reveals."""
        filter_str = (
            f"scale=iw*{1.0}:ih*{1.0},"
            f"crop='iw:min(ih*{reveal_speed}*t,ih):0:0'"
        )
        sync_points = [1.0, 2.5, 4.0, 5.5]
        return AnimationSpec(
            name="animated_diagrams",
            filter=filter_str,
            duration_seconds=duration_seconds,
            layers=1,
            audio_sync_points=sync_points,
        )

    def explanatory_reveals(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        pulse_speed: float = 1.0,
    ) -> AnimationSpec:
        """Explanatory reveals: highlighting key elements as they're discussed."""
        filter_str = (
            f"scale=iw*{1.05}:ih*{1.05},"
            f"crop='iw/1.05:ih/1.05:"
            f"(0.02*iw*sin(t*{pulse_speed})):"
            f"(0.02*ih*cos(t*{pulse_speed}))'"
        )
        sync_points = [0.5, 2.0, 3.5, 5.0, 6.5]
        return AnimationSpec(
            name="explanatory_reveals",
            filter=filter_str,
            duration_seconds=duration_seconds,
            layers=1,
            audio_sync_points=sync_points,
        )

    # -- History -------------------------------------------------------

    def timeline_progression(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        advance_speed: float = 0.7,
    ) -> AnimationSpec:
        """Timeline progression: elements appearing chronologically."""
        filter_str = (
            f"scale=iw*{1.0}:ih*{1.0},"
            f"crop='iw:min(ih*{advance_speed}*t,ih):0:0'"
        )
        sync_points = [1.0, 2.5, 4.0, 5.5, 7.0]
        return AnimationSpec(
            name="timeline_progression",
            filter=filter_str,
            duration_seconds=duration_seconds,
            layers=1,
            audio_sync_points=sync_points,
        )

    def archival_transitions(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        grain_amount: float = 0.02,
    ) -> AnimationSpec:
        """Archival-style transitions: film grain, slight jitter."""
        filter_str = (
            f"scale=iw*{1.02}:ih*{1.02},"
            f"crop='iw/1.02:ih/1.02:"
            f"({grain_amount}*iw*sin(t*5)):"
            f"({grain_amount}*ih*cos(t*4))'"
        )
        filter_str += f",noise=alls={grain_amount*50}:allsf=t+u"
        sync_points = [0.5, 2.0, 3.5, 5.0]
        return AnimationSpec(
            name="archival_transitions",
            filter=filter_str,
            duration_seconds=duration_seconds,
            layers=1,
            audio_sync_points=sync_points,
        )

    def visual_emphasis(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        pulse_amount: float = 0.05,
    ) -> AnimationSpec:
        """Visual emphasis: pulsing highlights on key elements."""
        filter_str = (
            f"scale=iw*{1.0}:ih*{1.0},"
            f"crop='iw:ih:"
            f"0:0'"
        )
        filter_str += f",hue='h=sin(t*{pulse_amount}*4)*5:sat=1+{pulse_amount}*sin(t*{pulse_amount}*4)'"
        sync_points = [0.5, 1.5, 2.5, 3.5, 4.5, 5.5]
        return AnimationSpec(
            name="visual_emphasis",
            filter=filter_str,
            duration_seconds=duration_seconds,
            layers=1,
            audio_sync_points=sync_points,
        )

    # -- selection -----------------------------------------------------

    def select_strategy(
        self,
        subject: str,
        environment: str,
        subject_motion: str,
        duration_seconds: float,
        width: int,
        height: int,
    ) -> AnimationSpec:
        """Select the best animation strategy for a scene's content.

        Analyzes subject, environment, and motion to pick the most
        appropriate animation strategy. Falls back to smooth camera
        motion if no specific strategy matches.
        """
        combined = (subject + " " + environment + " " + subject_motion).lower()

        # Ocean / water
        if any(w in combined for w in ("ocean", "water", "sea", "marine", "wave", "tide", "current")):
            if any(w in combined for w in ("crash", "breaking", "storm", "rough")):
                return self.wave_crash(duration_seconds, width, height)
            return self.ocean_flow(duration_seconds, width, height)

        # Space
        if any(w in combined for w in ("space", "star", "planet", "galaxy", "universe", "cosmos", "orbit")):
            if any(w in combined for w in ("orbit", "orbital", "revolve")):
                return self.orbital_motion(duration_seconds, width, height)
            if any(w in combined for w in ("transition", "pull", "reveal", "zoom out")):
                return self.camera_transition_space(duration_seconds, width, height)
            return self.star_movement(duration_seconds, width, height)

        # Technology
        if any(w in combined for w in ("ai", "neural", "network", "algorithm", "data", "circuit", "technology", "digital")):
            if any(w in combined for w in ("circuit", "trace", "flow")):
                return self.circuit_movement(duration_seconds, width, height)
            if any(w in combined for w in ("interface", "dashboard", "control")):
                return self.animated_interface(duration_seconds, width, height)
            if any(w in combined for w in ("reveal", "progressive", "step")):
                return self.progressive_reveal(duration_seconds, width, height)

        # Nature
        if any(w in combined for w in ("nature", "forest", "tree", "plant", "animal", "wildlife", "bird")):
            if any(w in combined for w in ("sway", "wind", "leaf", "grass")):
                return self.environmental_movement(duration_seconds, width, height)
            return self.smooth_camera_motion(duration_seconds, width, height)

        # Cities
        if any(w in combined for w in ("city", "urban", "building", "street", "traffic", "architecture")):
            if any(w in combined for w in ("activity", "traffic", "people", "crowd")):
                return self.environmental_activity(duration_seconds, width, height)
            return self.cinematic_camera_movement(duration_seconds, width, height)

        # Science
        if any(w in combined for w in ("science", "physics", "chemistry", "biology", "experiment", "research", "diagram")):
            if any(w in combined for w in ("diagram", "chart", "graph", "explain", "label")):
                return self.animated_diagrams(duration_seconds, width, height)
            return self.explanatory_reveals(duration_seconds, width, height)

        # History
        if any(w in combined for w in ("history", "ancient", "war", "civilization", "empire", "archival", "timeline")):
            if any(w in combined for w in ("timeline", "chronology", "progression")):
                return self.timeline_progression(duration_seconds, width, height)
            if any(w in combined for w in ("archival", "archive", "old", "vintage")):
                return self.archival_transitions(duration_seconds, width, height)
            return self.visual_emphasis(duration_seconds, width, height)

        # Default: smooth camera motion
        return self.smooth_camera_motion(duration_seconds, width, height)


# Module-level instance
animation_strategy = AnimationStrategy()


def select_animation(**kwargs) -> AnimationSpec:
    """Convenience function using the module-level AnimationStrategy."""
    return animation_strategy.select_strategy(**kwargs)
