"""
Multi-object person tracking using Norfair (IoU association) for real-time streaming.

Design Notes:
- Production baseline uses Norfair Tracker with a custom IoU distance function.
- This is NOT ByteTrack. Comments historically said "ByteTrack"; that was inaccurate.
- No facial or biometric features are used—tracking is purely box-based on motion/overlap.
- Each person is assigned a stable integer ID during their presence in the scene.
- Timestamps are maintained for each tracker (first seen, last seen).
- Occlusion robustness: tracks are kept 'alive' for a few frames even if detections disappear.
- Future ByteTrack experiments (Roboflow trackers) must stay behind this PersonTracker API.
  See docs/eval/bytetrack-experiment-prep.md — do not activate ByteTrack in production yet.

Dependencies (install via pip if missing):
  pip install norfair==2.2.0

API:
- PersonTracker.update(detections, timestamp) --> returns list of TrackedPerson
"""

from typing import List, Tuple, Dict, Optional, Any
import numpy as np
import time

from boxes import iou_distance
from classes import canonicalize_class

try:
    from norfair import Detection, Tracker
    from norfair.tracker import TrackedObject
except ImportError:
    Detection = None  # type: ignore
    Tracker = None  # type: ignore
    TrackedObject = Any  # type: ignore

class TrackedPerson:
    """
    Data structure for one tracked person.
    """
    def __init__(self,
                 track_id: int,
                 bbox: Tuple[int, int, int, int],
                 confidence: float,
                 first_seen: float,
                 last_seen: float,
                 class_name: str = "person",
                 observed: bool = True):
        self.track_id = track_id
        self.bbox = bbox  # (x1, y1, x2, y2)
        self.confidence = confidence
        self.first_seen = first_seen  # unix timestamp
        self.last_seen = last_seen    # unix timestamp
        self.observed = observed  # False for retained, unobserved tracks
        self.class_name = class_name  # e.g. Drowning, Swimming, person (from fine-tuned model)

    def to_dict(self):
        return {
            "track_id": self.track_id,
            "bbox": self.bbox,
            "confidence": self.confidence,
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
            "class_name": self.class_name,
            "observed": self.observed,
        }

class PersonTracker:
    """
    Multi-person tracker using Norfair IoU association for stable ID assignment.

    Usage:
        tracker = PersonTracker(max_staleness=..., iou_threshold=...)
        tracked = tracker.update(detections, timestamp)

    detections: list of (x1, y1, x2, y2, conf) for each person in frame
    timestamp: float (seconds, e.g. from time.time())
    """
    def __init__(
        self,
        max_staleness: float = 1.0,        # seconds without detection before removing track
        min_detection_conf: float = 0.2,   # ignores extremely weak boxes (should match detector)
        iou_threshold: float = 0.70,       # max 1-IoU; 0.70 accepts IoU >= 0.30
        backend: str = "norfair",          # "norfair" | "botsort" | "bytetrack" | "ocsort"
    ):
        """
        max_staleness: after how many seconds with no detection do we delete a track?
        iou_threshold: max 1-IoU for a match. 0.70 accepts IoU >= 0.30. Lower is stricter.
        backend: tracking backend ("norfair" default; "botsort"/"bytetrack"/"ocsort" require `trackers`)
        """
        self.min_detection_conf = min_detection_conf
        self.iou_threshold = iou_threshold
        self.max_staleness = max_staleness
        self.backend = (backend or "norfair").strip().lower()
        self._sv = None

        if self.backend in ("botsort", "bytetrack", "ocsort"):
            try:
                import supervision as sv
                import trackers as _trackers
                self._sv = sv
                if self.backend == "botsort":
                    self.tracker = _trackers.BoTSORTTracker(
                        track_activation_threshold=max(min_detection_conf, 0.25),
                        high_conf_det_threshold=0.35,
                        minimum_consecutive_frames=1,
                        minimum_iou_threshold_first_assoc=0.15,
                        enable_cmc=False,
                        lost_track_buffer=45,
                    )
                elif self.backend == "bytetrack":
                    self.tracker = _trackers.ByteTrackTracker(
                        track_activation_threshold=max(min_detection_conf, 0.25),
                        high_conf_det_threshold=0.35,
                        minimum_consecutive_frames=1,
                        minimum_iou_threshold=0.15,
                        lost_track_buffer=45,
                    )
                else:
                    self.tracker = _trackers.OCSORTTracker(
                        high_conf_det_threshold=0.35,
                        minimum_consecutive_frames=1,
                        minimum_iou_threshold=0.15,
                        lost_track_buffer=45,
                    )
            except ImportError as e:
                print(
                    f"⚠️ Tracker backend '{self.backend}' unavailable ({e}); "
                    "falling back to 'norfair'."
                )
                self.backend = "norfair"

        if self.backend == "norfair":
            if Tracker is None or Detection is None:
                raise ImportError(
                    "Please install norfair (production tracker): "
                    "pip install norfair==2.2.0  (or: pip install -r ai/requirements.txt)"
                )
            # Norfair config: only 2D boxes (no appearance/descriptors)
            self.tracker = Tracker(
                distance_function=self._iou_distance,
                distance_threshold=self.iou_threshold,
                initialization_delay=0,  # start tracks immediately
                hit_counter_max=10,      # how many missed frames before removing a track
                past_detections_length=2
            )
        # For timestamps
        self.first_seen: Dict[int, float] = {}  # track_id -> first time seen
        self.last_seen: Dict[int, float] = {}   # track_id -> last time this id matched a box

    @staticmethod
    def _bbox_to_points(bbox: Tuple[int, int, int, int]) -> np.ndarray:
        """
        Norfair expects detections as array-of-points, for boxes we use (center_x, center_y)
        """
        x1, y1, x2, y2 = bbox
        center = np.array([[ (x1 + x2) / 2, (y1 + y2) / 2 ]])
        return center

    @staticmethod
    def _iou_distance(detection: Detection, tracked_object: TrackedObject) -> float:
        """
        Computes 1-IOU (for minimization) between detection and tracker.
        Norfair expects distance_function to return low values for *closer* objects.
        """
        box_a = detection.data["bbox"]
        box_b = tracked_object.last_detection.data["bbox"]
        return iou_distance(box_a, box_b)

    def update(
        self,
        detections: List[Tuple[int, int, int, int, float]],
        timestamp: Optional[float] = None
    ) -> List[TrackedPerson]:
        """
        Run tracking step for the current frame.
        detections: list of (x1, y1, x2, y2, conf) or (x1, y1, x2, y2, conf, class_name)
        timestamp: current frame time (seconds). If None, uses time.time().
        Returns list of TrackedPerson visible in this frame.
        """
        if timestamp is None:
            timestamp = time.time()

        results: List[TrackedPerson] = []
        if self.backend != "norfair":
            filtered = [d for d in detections if d[4] >= self.min_detection_conf]
            if filtered:
                xyxy = np.array([[d[0], d[1], d[2], d[3]] for d in filtered], dtype=np.float32)
                confs = np.array([float(d[4]) for d in filtered], dtype=np.float32)
                class_names = np.array(
                    [canonicalize_class(d[5] if len(d) > 5 else "person") for d in filtered],
                    dtype=object,
                )
                sv_dets = self._sv.Detections(
                    xyxy=xyxy,
                    confidence=confs,
                    class_id=np.zeros(len(filtered), dtype=int),
                    data={"class_name": class_names},
                )
            else:
                sv_dets = self._sv.Detections.empty()

            tracked = self.tracker.update(sv_dets)
            if tracked.tracker_id is not None:
                out_names = tracked.data.get("class_name") if hasattr(tracked, "data") and tracked.data else None
                for i, tid_raw in enumerate(tracked.tracker_id):
                    if tid_raw is None:
                        continue
                    tid = int(tid_raw)
                    if tid < 0:
                        continue
                    bbox = tuple(int(round(v)) for v in tracked.xyxy[i])
                    conf = float(tracked.confidence[i]) if tracked.confidence is not None else 0.5
                    class_name = str(out_names[i]) if out_names is not None and i < len(out_names) else "person"
                    if tid not in self.first_seen:
                        self.first_seen[tid] = timestamp
                    self.last_seen[tid] = timestamp
                    results.append(TrackedPerson(
                        track_id=tid,
                        bbox=bbox,
                        confidence=conf,
                        first_seen=self.first_seen[tid],
                        last_seen=self.last_seen[tid],
                        class_name=class_name,
                    ))
        else:
            norfair_detections = []
            for det in detections:
                x1, y1, x2, y2, conf = det[0], det[1], det[2], det[3], det[4]
                class_name = canonicalize_class(det[5] if len(det) > 5 else "person")
                if conf < self.min_detection_conf:
                    continue
                points = self._bbox_to_points((x1, y1, x2, y2))
                norfair_det = Detection(
                    points=points,
                    scores=np.array([conf]),
                    data={"bbox": np.array([x1, y1, x2, y2]),
                          "confidence": conf,
                          "class_name": class_name}
                )
                norfair_detections.append(norfair_det)

            current_observations = {id(det) for det in norfair_detections}
            tracked_objects = self.tracker.update(norfair_detections)
            for obj in tracked_objects:
                tid = obj.id
                detection = obj.last_detection
                bbox = tuple(int(v) for v in detection.data["bbox"])
                conf = float(detection.data["confidence"])
                class_name = detection.data.get("class_name", "person")
                # Norfair retains last_detection during missed frames. Its old
                # box/class/confidence are not evidence of a new observation.
                observed = id(detection) in current_observations
                if observed:
                    if tid not in self.first_seen:
                        self.first_seen[tid] = timestamp
                    self.last_seen[tid] = timestamp
                elif tid not in self.last_seen or timestamp - self.last_seen[tid] > self.max_staleness:
                    continue
                person = TrackedPerson(
                    track_id=tid,
                    bbox=bbox,
                    confidence=conf,
                    first_seen=self.first_seen[tid],
                    last_seen=self.last_seen[tid],
                    class_name=class_name,
                    observed=observed,
                )
                results.append(person)

        # Clean up old track timestamps (not strictly needed per-frame, but helps)
        stale_ids = [
            tid for tid, last in self.last_seen.items()
            if (timestamp - last) > self.max_staleness
        ]
        for tid in stale_ids:
            self.first_seen.pop(tid, None)
            self.last_seen.pop(tid, None)

        return results

# Example Usage:
# ------------------
# from ai.tracker import PersonTracker
# tracker = PersonTracker()
# while True:
#     detections = person_detector(frame)  # list of (x1,y1,x2,y2,conf)
#     tracked_people = tracker.update(detections, timestamp=now)
#     for track in tracked_people:
#         print(track.to_dict())
#
# This will assign persistent track IDs, smooth out detection dropout, and enable downstream logic.
