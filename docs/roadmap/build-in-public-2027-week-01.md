# Build in public — Week 1, January 2027

Two original stories per week, not five duplicate posts. Adapt each story to the platform. Review footage rights and privacy, particularly identifiable beachgoers, before publication. Never imply real distress or confirmed rescue performance.

## Tuesday — One bounding box isn't intelligence

**Hook:** "A computer vision model can detect a person. But can it remember the right person?"

**Reel/Short (30–40s)**
- 0–4s: A wide beach shot from Bardan's own footage. Text: "Detection is only the beginning."
- 4–12s: Screen recording of the two-person synthetic regression (clearly labelled synthetic). Show each ID attached to its own position.
- 12–22s: Show track evidence: time-stamped image-space observations, risk factors, and an unavailable pose.
- 22–30s: Show the test output and contrast observed evidence with a guessed location. Text: "A lost track is not a safe exit."
- 30–38s: Direct-to-camera: "I'm building Beach Assistant as decision support for lifeguards. Next: independent real-world validation."
- Audio: voice-over first, optional original restrained ambient/electronic bed. Use a real ocean recording only when authorized.

**LinkedIn draft**

A bounding box isn't intelligence.

This week I returned to Beach Assistant, my computer vision research prototype for beach monitoring, and focused on a less glamorous but fundamental question: can the system attach the right observation to the right person, over time?

I found issues in per-track coordinates, playback timestamps, occlusion handling and alert logic. I corrected the observation flow and added regression tests, including a synthetic two-person case.

The next step isn't another flashy model swap. It's independent validation on real beach footage with human-annotated identities and visibility.

My goal is decision support for lifeguards, not an autonomous rescue system. I'm documenting this journey openly throughout 2027.

If you work in computer vision, surf lifesaving or spatial AI, I'd love to hear how you approach testing tracking under wave occlusion.

**Instagram / Facebook:** A bounding box is not enough. I'm building Beach Assistant to explore how computer vision can support human beach monitoring. This week's work: track identity, timestamps and uncertainty. Synthetic regression verified; real-world validation is next.

**TikTok / Shorts title:** Can AI remember the right swimmer? | Beach Assistant
**CTA:** Follow the build — what should I test next?

## Friday — A beach in space and time

Show a screen recording of a short x/y/time track history and a simple conceptual diagram of the water plane. Label the diagram illustrative, not measured 3D. Explain why camera movement, perspective and distance mean that image pixels are not metres. End with the plan to use camera calibration and independent labels.

**Assets needed:** authorized beach video with optional stationary camera view, separate drone establishing shot, 9:16 and 16:9 exports, and a clear screen recording from the review branch. Avoid identifiable faces when possible.
