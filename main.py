import time
import cv2
import scenedetect
import subprocess
import argparse
import re
import sys
import shutil
from scenedetect import open_video, SceneManager
from scenedetect.detectors import ContentDetector
import os

_YOLO_ENABLED = os.environ.get("ENABLE_YOLO", "false").lower() in ("1", "true", "yes")
try:
    if _YOLO_ENABLED:
        from ultralytics import YOLO
        import torch
    else:
        YOLO = None
        torch = None
except ImportError:
    YOLO = None
    torch = None


def _torch_cuda_available() -> bool:
    """Safe check — returns False when torch is not installed or CUDA is unavailable."""
    return bool(torch is not None and getattr(torch, "cuda", None) and torch.cuda.is_available())
import numpy as np
from tqdm import tqdm
import yt_dlp
import mediapipe as mp
# import whisper (replaced by faster_whisper inside function)
from google import genai
try:
    from openai import OpenAI
except Exception:
    OpenAI = None
from dotenv import load_dotenv
import json
from typing import Any, Dict, List, Optional, cast

from backend.app.services.clip_count_policy import (
    ABSOLUTE_CLIP_MAX_PER_JOB,
    ClipCountConfig,
    resolve_clip_count_config,
    resolve_clip_score_threshold_config,
    select_dynamic_clips,
    split_clips_by_score_threshold,
)
from backend.app.services.provider_fallback_policy import (
    ProviderFallbackExhaustedError,
    build_provider_chain,
    resolve_provider_fallback_config,
    run_provider_with_fallback,
)
from backend.app.services.viral_score_policy import ensure_hook_variants, normalize_clip_scoring

import threading
import warnings
warnings.filterwarnings("ignore", category=UserWarning, module='google.protobuf')

# Load environment variables
load_dotenv()

# --- Constants ---
ASPECT_RATIO = 9 / 16
# Absolute hard ceiling to avoid excessive output; single source of truth shared with clip_count_policy.
MAX_SHORTS_PER_GENERATION = ABSOLUTE_CLIP_MAX_PER_JOB
DEFAULT_AI_PROVIDER = "gemini"
DEFAULT_VERTICAL_HEIGHT = 1920
DEFAULT_VERTICAL_WIDTH = 1080
FOUR_K_VERTICAL_HEIGHT = 3840
FOUR_K_VERTICAL_WIDTH = 2160
DEFAULT_SHORTS_PROFILE = "hd_quality"
TRANSCRIPT_CACHE_FILE = "_transcript_cache.json"
WHISPER_SPEED_PROFILES = {
    "fast": {
        "model_size": "small",
        "beam_size": 1,
        "best_of": 1,
        "condition_on_previous_text": False,
        "vad_filter": True,
        "compute_type": "int8",
        "cpu_threads": 0,
        "num_workers": 1,
        "chunk_length": 30,
        "language": "",
    },
    "balanced": {
        "model_size": "small",
        "beam_size": 2,
        "best_of": 2,
        "condition_on_previous_text": True,
        "vad_filter": True,
        "compute_type": "int8",
        "cpu_threads": 0,
        "num_workers": 1,
        "chunk_length": 30,
        "language": "",
    },
    "accurate": {
        "model_size": "medium",
        "beam_size": 5,
        "best_of": 5,
        "condition_on_previous_text": True,
        "vad_filter": True,
        "compute_type": "int8",
        "cpu_threads": 0,
        "num_workers": 1,
        "chunk_length": 30,
        "language": "",
    },
}
SHORTS_PROFILE_PRESETS = {
    "hd_fast": {
        "output_quality": "hd",
        "ffmpeg_preset": "veryfast",
        "ffmpeg_crf": "20",
        "cut_preset": "veryfast",
        "cut_crf": "19",
        "audio_bitrate": "160k",
    },
    "hd_quality": {
        "output_quality": "hd",
        "ffmpeg_preset": "medium",
        "ffmpeg_crf": "18",
        "cut_preset": "medium",
        "cut_crf": "18",
        "audio_bitrate": "192k",
    },
    "4k_max": {
        "output_quality": "4k",
        "ffmpeg_preset": "slow",
        "ffmpeg_crf": "16",
        "cut_preset": "medium",
        "cut_crf": "17",
        "audio_bitrate": "192k",
    },
}
LONG_VIDEO_FAST_MODE_MIN_SECONDS = 20 * 60
LONG_VIDEO_FAST_TRACK_DETECT_INTERVAL = 3
LONG_VIDEO_FAST_YOLO_INTERVAL_FRAMES = 8
LONG_VIDEO_FAST_SCENE_WARMUP_FRAMES = 4
LONG_VIDEO_FAST_NO_FACE_YOLO_TRIGGER = 3


def _get_system_load_snapshot():
    cpu_count = os.cpu_count() or 1
    try:
        load_1m = os.getloadavg()[0]
    except Exception:
        load_1m = 0.0
    load_ratio = (load_1m / cpu_count) if cpu_count > 0 else 0.0

    mem_available_gb = None
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as f:
            lines = f.readlines()
        mem_avail_line = next((ln for ln in lines if ln.startswith("MemAvailable:")), None)
        if mem_avail_line:
            kb = int(mem_avail_line.split()[1])
            mem_available_gb = kb / (1024 * 1024)
    except Exception:
        pass

    return {
        "cpu_count": cpu_count,
        "load_1m": load_1m,
        "load_ratio": load_ratio,
        "mem_available_gb": mem_available_gb,
    }


def _pick_auto_shorts_profile(video_duration_sec=None):
    """
    Adaptive profile picker for clip generator.
    Chooses between hd_fast and 4k_max based on duration + host load.
    """
    snap = _get_system_load_snapshot()
    load_ratio = snap["load_ratio"]
    mem_available_gb = snap["mem_available_gb"]
    duration_sec = float(video_duration_sec or 0.0)

    # Safety first: under pressure, always use hd_fast.
    if load_ratio >= 0.90:
        return "hd_fast", f"high_cpu_load:{load_ratio:.2f}"
    if mem_available_gb is not None and mem_available_gb < 1.5:
        return "hd_fast", f"low_ram:{mem_available_gb:.2f}GB"

    # Prefer 4K only for shorter jobs on healthy machines.
    if duration_sec > 0:
        if duration_sec <= 90 and load_ratio <= 0.55 and (mem_available_gb is None or mem_available_gb >= 4.0):
            return "4k_max", f"short_video:{duration_sec:.0f}s_healthy_host"
        return "hd_fast", f"duration_guard:{duration_sec:.0f}s"

    # Duration unknown: default conservative.
    return "hd_fast", "unknown_duration"


def _ffmpeg_threads_args() -> List[str]:
    """
    Optional ffmpeg thread tuning from env.
    0 / unset means ffmpeg auto threading.
    """
    raw = os.getenv("SHORTS_FFMPEG_THREADS", "0").strip()
    try:
        threads = int(raw)
    except ValueError:
        return []
    return ["-threads", str(threads)] if threads > 0 else []


def _resolve_tracking_config(source_duration_sec: float, clip_duration_sec: float) -> Dict[str, Any]:
    detect_interval = _parse_int_env("SHORTS_TRACK_DETECT_INTERVAL", 2, minimum=1)
    face_detect_max_dim = _parse_int_env("SHORTS_FACE_DETECT_MAX_DIM", 960, minimum=320)
    yolo_detect_max_dim = _parse_int_env("SHORTS_YOLO_DETECT_MAX_DIM", 960, minimum=320)
    yolo_interval_frames = _parse_int_env("SHORTS_YOLO_INTERVAL_FRAMES", 6, minimum=1)
    scene_warmup_frames = _parse_int_env("SHORTS_SCENE_WARMUP_FRAMES", 6, minimum=0)
    no_face_yolo_trigger = _parse_int_env("SHORTS_NO_FACE_YOLO_TRIGGER", 2, minimum=1)

    long_video_min_seconds = _parse_int_env(
        "SHORTS_LONG_VIDEO_MIN_SECONDS",
        LONG_VIDEO_FAST_MODE_MIN_SECONDS,
        minimum=60,
    )
    long_video_fast_mode_enabled = _parse_bool_env("SHORTS_LONG_VIDEO_FAST_MODE", True)
    source_sec = float(source_duration_sec or 0.0)
    long_video_auto_applied = False

    if long_video_fast_mode_enabled and source_sec >= float(long_video_min_seconds):
        detect_interval = max(
            detect_interval,
            _parse_int_env(
                "SHORTS_LONG_VIDEO_TRACK_DETECT_INTERVAL",
                LONG_VIDEO_FAST_TRACK_DETECT_INTERVAL,
                minimum=1,
            ),
        )
        yolo_interval_frames = max(
            yolo_interval_frames,
            _parse_int_env(
                "SHORTS_LONG_VIDEO_YOLO_INTERVAL_FRAMES",
                LONG_VIDEO_FAST_YOLO_INTERVAL_FRAMES,
                minimum=1,
            ),
        )
        scene_warmup_frames = min(
            scene_warmup_frames,
            _parse_int_env(
                "SHORTS_LONG_VIDEO_SCENE_WARMUP_FRAMES",
                LONG_VIDEO_FAST_SCENE_WARMUP_FRAMES,
                minimum=0,
            ),
        )
        no_face_yolo_trigger = max(
            no_face_yolo_trigger,
            _parse_int_env(
                "SHORTS_LONG_VIDEO_NO_FACE_YOLO_TRIGGER",
                LONG_VIDEO_FAST_NO_FACE_YOLO_TRIGGER,
                minimum=1,
            ),
        )
        long_video_auto_applied = True

    return {
        "detect_interval": detect_interval,
        "face_detect_max_dim": face_detect_max_dim,
        "yolo_detect_max_dim": yolo_detect_max_dim,
        "yolo_interval_frames": yolo_interval_frames,
        "scene_warmup_frames": scene_warmup_frames,
        "no_face_yolo_trigger": no_face_yolo_trigger,
        "long_video_auto_applied": long_video_auto_applied,
        "source_duration_sec": source_sec,
        "clip_duration_sec": float(clip_duration_sec or 0.0),
    }

GEMINI_PROMPT_TEMPLATE = """
You are a senior short-form video editor optimizing for virality.

GOAL:
Select up to {max_shorts} highest-performing clips for TikTok, Instagram Reels, and YouTube Shorts.

⚠️ FFMPEG TIME CONTRACT — STRICT REQUIREMENTS:
- Return timestamps in ABSOLUTE SECONDS from the start of the video.
- Timestamps must be numbers with max 3 decimals.
- Ensure 0 ≤ start < end ≤ VIDEO_DURATION_SECONDS.
- Each clip between 15 and 60 s (inclusive).
- Prefer starting 0.2–0.4 s BEFORE the hook and ending 0.2–0.4 s AFTER the payoff.
- Never cut in the middle of a word or sentence; align to natural speech boundaries from WORDS_JSON.
- Avoid heavy overlap between selected clips and prioritize unique moments.
- If fewer strong moments exist, return fewer clips (quality over quantity).

VIDEO_DURATION_SECONDS: {video_duration}

TRANSCRIPT_TEXT (raw):
{transcript_text}

WORDS_JSON (array of {{w, s, e}} where s/e are seconds):
{words_json}

STRICT EXCLUSIONS:
- No generic intros/outros or purely sponsorship segments unless they contain the hook.
- No clips < 15 s or > 60 s.
- Return at most {max_shorts} clips.

VIRAL PRIORITY:
- First 2 seconds must hit hard (surprise, conflict, bold claim, problem/result).
- Clear payoff and practical value.
- Emotional trigger (curiosity, urgency, identity, fear of missing out).
- Strong comment/share potential.
- Standalone context that still makes sense without full-video context.
- Pacing: short punchy sentences, rhythm that keeps viewers watching.
- Surprise/twist: unexpected reveal, counterintuitive fact, or dramatic turn.
- Context independence: viewer understands everything without having watched earlier.

SCORING GUIDE — score each dimension 0-100 with real signal, not generic 70s:
- hook_strength: How instantly attention-grabbing are the first 2 seconds? (silence/flat open = low)
- emotion_shift: Does the emotional state change during the clip? (flat monotone = low)
- clarity: Is the message 100% clear to someone who never saw the full video?
- cta_presence: Does it naturally invite comment / share / follow? (vague ending = low)
- novelty: Is this unexpected, surprising, or fresh compared to typical content?
- pacing_score: Are sentences short, punchy, and fast-moving? (long rambling = low)
- surprise_factor: Is there a twist, reveal, or unexpected turn? (predictable = low)
- context_independence: Fully understood without prior video context? (needs setup = low)
- total_score: Weighted overall virality 0-100. Weight: hook_strength 20%, emotion_shift 15%,
  clarity 15%, novelty 15%, pacing_score 15%, surprise_factor 10%, context_independence 10%.

OUTPUT — RETURN ONLY VALID JSON (no markdown, no comments). Order clips best-to-worst by viral potential.
Descriptions should be short, punchy, and include a concise CTA relevant to the clip:
{{
  "shorts": [
    {{
      "start": <number in seconds, e.g., 12.340>,
      "end": <number in seconds, e.g., 37.900>,
      "video_description_for_tiktok": "<description for TikTok oriented to get views>",
      "video_description_for_instagram": "<description for Instagram oriented to get views>",
      "video_title_for_youtube_short": "<title for YouTube Short oriented to get views 100 chars max>",
      "viral_hook_text": "<SHORT punchy text overlay (max 10 words). MUST BE IN THE SAME LANGUAGE AS THE VIDEO TRANSCRIPT. Examples: 'POV: You realized...', 'Did you know?', 'Stop doing this!'>",
      "score_breakdown": {{
        "hook_strength": "<0-100>",
        "emotion_shift": "<0-100>",
        "clarity": "<0-100>",
        "cta_presence": "<0-100>",
        "novelty": "<0-100>",
        "pacing_score": "<0-100>",
        "surprise_factor": "<0-100>",
        "context_independence": "<0-100>",
        "total_score": "<0-100>"
      }},
      "emotional_arc": "<2-sentence mini-story arc: setup → tension/shift → payoff in this clip>",
      "selection_reason": "<one short sentence why this clip was selected>"
    }}
  ]
}}
"""

# Load the YOLO model once (only when ENABLE_YOLO=true)
model = YOLO('yolov8n.pt') if YOLO is not None else None

# --- MediaPipe Setup ---
# Use thread-local storage so each worker thread gets its own FaceDetection instance.
# MediaPipe's Python bindings are not thread-safe; sharing a single instance across
# concurrent jobs causes race conditions and crashes.
mp_face_detection = getattr(mp.solutions, "face_detection")
_face_detection_local = threading.local()


def _get_face_detection():
    if not getattr(_face_detection_local, "instance", None):
        _face_detection_local.instance = mp_face_detection.FaceDetection(
            model_selection=1, min_detection_confidence=0.5
        )
    return _face_detection_local.instance

class SmoothedCameraman:
    """
    Handles smooth camera movement.
    Simplified Logic: "Heavy Tripod"
    Only moves if the subject leaves the center safe zone.
    Moves slowly and linearly.
    """
    def __init__(self, output_width, output_height, video_width, video_height):
        self.output_width = output_width
        self.output_height = output_height
        self.video_width = video_width
        self.video_height = video_height
        
        # Initial State
        self.current_center_x = video_width / 2
        self.target_center_x = video_width / 2
        
        # Calculate crop dimensions once
        self.crop_height = video_height
        self.crop_width = int(self.crop_height * ASPECT_RATIO)
        if self.crop_width > video_width:
             self.crop_width = video_width
             self.crop_height = int(self.crop_width / ASPECT_RATIO)
             
        # Safe Zone: 20% of the video width
        # As long as the target is within this zone relative to current center, DO NOT MOVE.
        self.safe_zone_radius = self.crop_width * 0.25

    def update_target(self, face_box):
        """
        Updates the target center based on detected face/person.
        """
        if face_box:
            x, y, w, h = face_box
            self.target_center_x = x + w / 2
    
    def get_crop_box(self, force_snap=False):
        """
        Returns the (x1, y1, x2, y2) for the current frame.
        """
        if force_snap:
            self.current_center_x = self.target_center_x
        else:
            diff = self.target_center_x - self.current_center_x
            
            # SIMPLIFIED LOGIC:
            # 1. Is the target outside the safe zone?
            if abs(diff) > self.safe_zone_radius:
                # 2. If yes, move towards it slowly (Linear Speed)
                # Determine direction
                direction = 1 if diff > 0 else -1
                
                # Speed: 2 pixels per frame (Slow pan)
                # If the distance is HUGE (scene change or fast movement), speed up slightly
                if abs(diff) > self.crop_width * 0.5:
                    speed = 15.0 # Fast re-frame
                else:
                    speed = 3.0  # Slow, steady pan
                
                self.current_center_x += direction * speed
                
                # Check if we overshot (prevent oscillation)
                new_diff = self.target_center_x - self.current_center_x
                if (direction == 1 and new_diff < 0) or (direction == -1 and new_diff > 0):
                    self.current_center_x = self.target_center_x
            
            # If inside safe zone, DO NOTHING (Stationary Camera)
                
        # Clamp center
        half_crop = self.crop_width / 2
        
        if self.current_center_x - half_crop < 0:
            self.current_center_x = half_crop
        if self.current_center_x + half_crop > self.video_width:
            self.current_center_x = self.video_width - half_crop
            
        x1 = int(self.current_center_x - half_crop)
        x2 = int(self.current_center_x + half_crop)
        
        x1 = max(0, x1)
        x2 = min(self.video_width, x2)
        
        y1 = 0
        y2 = self.video_height
        
        return x1, y1, x2, y2

class SpeakerTracker:
    """
    Tracks speakers over time to prevent rapid switching and handle temporary obstructions.
    """
    def __init__(self, stabilization_frames=15, cooldown_frames=30):
        self.active_speaker_id = None
        self.speaker_scores = {}  # {id: score}
        self.last_seen = {}       # {id: frame_number}
        self.locked_counter = 0   # How long we've been locked on current speaker
        
        # Hyperparameters
        self.stabilization_threshold = stabilization_frames # Frames needed to confirm a new speaker
        self.switch_cooldown = cooldown_frames              # Minimum frames before switching again
        self.last_switch_frame = -1000
        
        # ID tracking
        self.next_id = 0
        self.known_faces = [] # [{'id': 0, 'center': x, 'last_frame': 123}]

    def get_target(self, face_candidates, frame_number, width):
        """
        Decides which face to focus on.
        face_candidates: list of {'box': [x,y,w,h], 'score': float}
        """
        current_candidates = []
        
        # 1. Match faces to known IDs (simple distance tracking)
        for face in face_candidates:
            x, y, w, h = face['box']
            center_x = x + w / 2
            
            best_match_id = -1
            min_dist = width * 0.15 # Reduced matching radius to avoid jumping in groups
            
            # Try to match with known faces seen recently
            for kf in self.known_faces:
                if frame_number - kf['last_frame'] > 30: # Forgot faces older than 1s (was 2s)
                    continue
                    
                dist = abs(center_x - kf['center'])
                if dist < min_dist:
                    min_dist = dist
                    best_match_id = kf['id']
            
            # If no match, assign new ID
            if best_match_id == -1:
                best_match_id = self.next_id
                self.next_id += 1
            
            # Update known face
            self.known_faces = [kf for kf in self.known_faces if kf['id'] != best_match_id]
            self.known_faces.append({'id': best_match_id, 'center': center_x, 'last_frame': frame_number})
            
            current_candidates.append({
                'id': best_match_id,
                'box': face['box'],
                'score': face['score']
            })

        # 2. Update Scores with decay
        for pid in list(self.speaker_scores.keys()):
             self.speaker_scores[pid] *= 0.85 # Faster decay (was 0.9)
             if self.speaker_scores[pid] < 0.1:
                 del self.speaker_scores[pid]

        # Add new scores
        for cand in current_candidates:
            pid = cand['id']
            # Score is purely based on size (proximity) now that we don't have mouth
            raw_score = cand['score'] / (width * width * 0.05)
            self.speaker_scores[pid] = self.speaker_scores.get(pid, 0) + raw_score

        # 3. Determine Best Speaker
        if not current_candidates:
            # If no one found, maintain last active speaker if cooldown allows
            # to avoid black screen or jump to 0,0
            return None 
            
        best_candidate = None
        max_score = -1
        
        for cand in current_candidates:
            pid = cand['id']
            total_score = self.speaker_scores.get(pid, 0)
            
            # Hysteresis: HUGE Bonus for current active speaker
            if pid == self.active_speaker_id:
                total_score *= 3.0 # Sticky factor
                
            if total_score > max_score:
                max_score = total_score
                best_candidate = cand

        # 4. Decide Switch
        if best_candidate:
            target_id = best_candidate['id']
            
            if target_id == self.active_speaker_id:
                self.locked_counter += 1
                return best_candidate['box']
            
            # New person
            if frame_number - self.last_switch_frame < self.switch_cooldown:
                old_cand = next((c for c in current_candidates if c['id'] == self.active_speaker_id), None)
                if old_cand:
                    return old_cand['box']
            
            self.active_speaker_id = target_id
            self.last_switch_frame = frame_number
            self.locked_counter = 0
            return best_candidate['box']
            
        return None

def _prepare_detection_frame(frame, max_dim: int = 960):
    """
    Downscale frame for detection speed and return inverse scale to map back.
    """
    height, width = frame.shape[:2]
    longest = max(height, width)
    if max_dim <= 0 or longest <= max_dim:
        return frame, 1.0

    scale = max_dim / float(longest)
    resized_w = max(2, int(round(width * scale)))
    resized_h = max(2, int(round(height * scale)))
    resized = cv2.resize(frame, (resized_w, resized_h), interpolation=cv2.INTER_AREA)
    inv_scale = 1.0 / scale
    return resized, inv_scale


def _clamp_box_to_frame(x: int, y: int, w: int, h: int, frame_w: int, frame_h: int):
    if frame_w <= 0 or frame_h <= 0:
        return None
    x = max(0, min(int(x), frame_w - 1))
    y = max(0, min(int(y), frame_h - 1))
    w = max(1, int(w))
    h = max(1, int(h))
    if x + w > frame_w:
        w = frame_w - x
    if y + h > frame_h:
        h = frame_h - y
    if w <= 0 or h <= 0:
        return None
    return [x, y, w, h]


def detect_face_candidates(frame, max_dim: int = 960):
    """
    Returns list of all detected faces using lightweight FaceDetection.
    """
    frame_h, frame_w = frame.shape[:2]
    det_frame, inv_scale = _prepare_detection_frame(frame, max_dim=max_dim)
    height, width, _ = det_frame.shape
    rgb_frame = cv2.cvtColor(det_frame, cv2.COLOR_BGR2RGB)
    results = _get_face_detection().process(rgb_frame)
    
    candidates = []
    
    if not results.detections:
        return []
        
    for detection in results.detections:
        bboxC = detection.location_data.relative_bounding_box
        x = int(max(0, round((bboxC.xmin * width) * inv_scale)))
        y = int(max(0, round((bboxC.ymin * height) * inv_scale)))
        w = int(max(1, round((bboxC.width * width) * inv_scale)))
        h = int(max(1, round((bboxC.height * height) * inv_scale)))
        
        clamped = _clamp_box_to_frame(x, y, w, h, frame_w, frame_h)
        if not clamped:
            continue
        cw, ch = clamped[2], clamped[3]
        candidates.append({
            'box': clamped,
            'score': cw * ch # Area as score
        })
            
    return candidates

def detect_person_yolo(frame, max_dim: int = 960):
    """
    Fallback: Detect largest person using YOLO when face detection fails.
    Returns [x, y, w, h] of the person's 'upper body' approximation.
    """
    if model is None:
        return None
    frame_h, frame_w = frame.shape[:2]
    det_frame, inv_scale = _prepare_detection_frame(frame, max_dim=max_dim)

    # Use the globally loaded model
    results = model(det_frame, verbose=False, classes=[0]) # class 0 is person
    
    if not results:
        return None
        
    best_box = None
    max_area = 0
    
    for result in results:
        boxes = result.boxes
        for box in boxes:
            x1, y1, x2, y2 = [int(round(float(i) * inv_scale)) for i in box.xyxy[0]]
            w = x2 - x1
            h = y2 - y1
            if w <= 0 or h <= 0:
                continue
            area = w * h
            
            if area > max_area:
                max_area = area
                # Focus on the top 40% of the person (head/chest) for framing
                # This approximates where the face is if we can't detect it directly
                face_h = int(h * 0.4)
                best_box = _clamp_box_to_frame(x1, y1, w, face_h, frame_w, frame_h)
                
    return best_box

def _even_dimension(value):
    value = max(2, int(round(value)))
    return value if value % 2 == 0 else value + 1

def _parse_positive_int_env(name):
    value = os.environ.get(name)
    if not value:
        return None
    try:
        parsed = int(value)
        return parsed if parsed > 0 else None
    except ValueError:
        print(f"⚠️ Ignoring invalid {name}={value!r}. Expected a positive integer.")
        return None


def _parse_int_env(name: str, default: int, minimum: Optional[int] = None) -> int:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    try:
        parsed = int(value)
    except ValueError:
        print(f"⚠️ Ignoring invalid {name}={value!r}. Using default={default}.")
        return default
    if minimum is not None and parsed < minimum:
        print(f"⚠️ Ignoring {name}={parsed}. Must be >= {minimum}. Using default={default}.")
        return default
    return parsed


def _parse_bool_env(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in ("1", "true", "yes", "y", "on")


def _resolve_clip_duration_bounds() -> tuple[float, float]:
    """
    Resolve clip duration limits from env.

    SHORTS_MIN_CLIP_SECONDS default: 45
    SHORTS_MAX_CLIP_SECONDS default: 90
    """
    min_clip = float(_parse_int_env("SHORTS_MIN_CLIP_SECONDS", 45, minimum=5))
    max_clip = float(_parse_int_env("SHORTS_MAX_CLIP_SECONDS", 90, minimum=10))
    if max_clip < min_clip:
        print(
            f"⚠️ SHORTS_MAX_CLIP_SECONDS={max_clip} < SHORTS_MIN_CLIP_SECONDS={min_clip}. "
            f"Using fallback max={min_clip}."
        )
        max_clip = min_clip
    return min_clip, max_clip


def _resolve_clip_count_config() -> ClipCountConfig:
    cfg = resolve_clip_count_config(os.environ)
    if cfg.max_per_job > MAX_SHORTS_PER_GENERATION:
        return ClipCountConfig(
            min_per_job=min(cfg.min_per_job, MAX_SHORTS_PER_GENERATION),
            max_per_job=MAX_SHORTS_PER_GENERATION,
            mode=cfg.mode,
        )
    return cfg


def _select_dynamic_shorts(
    clips: List[Dict[str, Any]],
    video_duration: float,
    min_required: int = 0,
) -> List[Dict[str, Any]]:
    cfg = _resolve_clip_count_config()
    threshold_cfg = resolve_clip_score_threshold_config(os.environ)
    selected, target = select_dynamic_clips(
        clips=clips,
        config=cfg,
        video_duration_sec=float(video_duration or 0.0),
    )
    surfaced, fallback = split_clips_by_score_threshold(selected, threshold_cfg)
    selected = surfaced or selected

    if min_required > 0 and len(selected) < min_required and len(clips) >= min_required:
        selected = clips[:min_required]
    if len(selected) > MAX_SHORTS_PER_GENERATION:
        selected = selected[:MAX_SHORTS_PER_GENERATION]

    if fallback and selected:
        selected[0]["fallback_clips"] = fallback
    print(
        f"✂️ Dynamic clip policy: mode={cfg.mode}, min={cfg.min_per_job}, max={cfg.max_per_job}, "
        f"candidates={len(clips)}, target={target}, selected={len(selected)}"
    )
    return selected


def _resolve_whisper_config(source_duration_sec: float = 0.0) -> Dict:
    requested_profile = os.environ.get("WHISPER_SPEED_PROFILE", "balanced").strip().lower()
    selected_profile = requested_profile
    profile_reason = "manual"

    if requested_profile == "auto":
        snap = _get_system_load_snapshot()
        load_ratio = float(snap.get("load_ratio") or 0.0)
        mem_available_gb = snap.get("mem_available_gb")
        duration_sec = float(source_duration_sec or 0.0)

        if (
            duration_sec >= 40 * 60
            or load_ratio >= 0.80
            or (mem_available_gb is not None and mem_available_gb < 2.5)
        ):
            selected_profile = "fast"
            profile_reason = "auto_long_or_busy_host"
        elif duration_sec <= 12 * 60 and load_ratio < 0.55 and (mem_available_gb is None or mem_available_gb >= 5.0):
            selected_profile = "accurate"
            profile_reason = "auto_short_high_quality"
        else:
            selected_profile = "balanced"
            profile_reason = "auto_balanced_host"

    if selected_profile not in WHISPER_SPEED_PROFILES:
        print(
            f"⚠️ Unknown WHISPER_SPEED_PROFILE={requested_profile!r}. "
            "Falling back to 'fast'."
        )
        selected_profile = "fast"
        profile_reason = "fallback_invalid_profile"

    defaults = WHISPER_SPEED_PROFILES[selected_profile]
    default_language = str(defaults.get("language", ""))
    language_hint = (os.environ.get("WHISPER_LANGUAGE_HINT", default_language) or "").strip().lower()
    requested_device = os.environ.get("WHISPER_DEVICE", "auto").strip().lower()
    if requested_device not in ("auto", "cpu", "cuda"):
        print(
            f"⚠️ Unknown WHISPER_DEVICE={requested_device!r}. "
            "Falling back to 'auto'."
        )
        requested_device = "auto"

    if requested_device == "auto":
        resolved_device = "cuda" if _torch_cuda_available() else "cpu"
    elif requested_device == "cuda" and not _torch_cuda_available():
        print("⚠️ WHISPER_DEVICE=cuda requested but CUDA/torch not available. Falling back to cpu.")
        resolved_device = "cpu"
    else:
        resolved_device = requested_device

    explicit_compute_type = os.environ.get("WHISPER_COMPUTE_TYPE", "").strip()
    if explicit_compute_type:
        compute_type = explicit_compute_type
    elif resolved_device == "cuda":
        compute_type = "float16"
    else:
        compute_type = defaults["compute_type"]

    return {
        "speed_profile": selected_profile,
        "profile_reason": profile_reason,
        "model_size": (os.environ.get("WHISPER_MODEL_SIZE", str(defaults.get("model_size", "small"))) or "small").strip(),
        "beam_size": _parse_int_env("WHISPER_BEAM_SIZE", defaults["beam_size"], minimum=1),
        "best_of": _parse_int_env("WHISPER_BEST_OF", defaults["best_of"], minimum=1),
        "vad_filter": _parse_bool_env("WHISPER_VAD_FILTER", defaults["vad_filter"]),
        "condition_on_previous_text": _parse_bool_env(
            "WHISPER_CONDITION_ON_PREVIOUS_TEXT",
            defaults["condition_on_previous_text"],
        ),
        "device": resolved_device,
        "compute_type": compute_type,
        "cpu_threads": _parse_int_env("WHISPER_CPU_THREADS", defaults["cpu_threads"], minimum=0),
        "num_workers": _parse_int_env("WHISPER_NUM_WORKERS", defaults["num_workers"], minimum=1),
        "chunk_length": _parse_int_env("WHISPER_CHUNK_LENGTH", defaults["chunk_length"], minimum=1),
        "language": language_hint or None,
    }

def get_render_profile(video_duration_sec=None):
    """
    Resolve active render profile for speed/quality tradeoff.
    Users can pick one preset with SHORTS_PROFILE and still override
    each field via env vars.
    """
    requested_profile = os.environ.get("SHORTS_PROFILE", DEFAULT_SHORTS_PROFILE).strip().lower()
    if requested_profile == "auto":
        requested_profile, reason = _pick_auto_shorts_profile(video_duration_sec)
        print(f"🤖 SHORTS_PROFILE=auto → {requested_profile} ({reason})")

    if requested_profile not in SHORTS_PROFILE_PRESETS:
        print(
            f"⚠️ Unknown SHORTS_PROFILE={requested_profile!r}. "
            f"Falling back to {DEFAULT_SHORTS_PROFILE}."
        )
        requested_profile = DEFAULT_SHORTS_PROFILE

    profile = dict(SHORTS_PROFILE_PRESETS[requested_profile])
    profile["output_quality"] = os.environ.get("SHORTS_OUTPUT_QUALITY", profile["output_quality"]).strip().lower()
    profile["ffmpeg_preset"] = os.environ.get("SHORTS_FFMPEG_PRESET", profile["ffmpeg_preset"]).strip()
    profile["ffmpeg_crf"] = os.environ.get("SHORTS_FFMPEG_CRF", profile["ffmpeg_crf"]).strip()
    profile["cut_preset"] = os.environ.get("SHORTS_CUT_PRESET", profile["cut_preset"]).strip()
    profile["cut_crf"] = os.environ.get("SHORTS_CUT_CRF", profile["cut_crf"]).strip()
    profile["audio_bitrate"] = os.environ.get("SHORTS_AUDIO_BITRATE", profile["audio_bitrate"]).strip()
    return requested_profile, profile

def get_vertical_output_resolution(default_quality="hd"):
    """
    Resolve output dimensions for Shorts/Reels/TikTok exports.
    Default is HD vertical (1080x1920). Set SHORTS_OUTPUT_QUALITY=4k
    for UHD vertical (2160x3840), or override height with SHORTS_OUTPUT_HEIGHT.
    """
    quality = os.environ.get("SHORTS_OUTPUT_QUALITY", default_quality).strip().lower()
    custom_height = _parse_positive_int_env("SHORTS_OUTPUT_HEIGHT")
    custom_width = _parse_positive_int_env("SHORTS_OUTPUT_WIDTH")

    if custom_height and custom_width:
        output_height = _even_dimension(custom_height)
        output_width = _even_dimension(custom_width)
        if abs((output_width / output_height) - ASPECT_RATIO) > 0.01:
            output_width = _even_dimension(output_height * ASPECT_RATIO)
            print(f"⚠️ SHORTS_OUTPUT_WIDTH adjusted to {output_width} to keep 9:16.")
    elif custom_height:
        output_height = _even_dimension(custom_height)
        output_width = _even_dimension(output_height * ASPECT_RATIO)
    elif quality in {"4k", "uhd", "2160p"}:
        output_width, output_height = FOUR_K_VERTICAL_WIDTH, FOUR_K_VERTICAL_HEIGHT
    else:
        output_width, output_height = DEFAULT_VERTICAL_WIDTH, DEFAULT_VERTICAL_HEIGHT

    return output_width, output_height

def resize_frame(frame, size):
    """
    Resize with better interpolation than OpenCV's default.
    `size` is (width, height), matching cv2.resize.
    """
    target_w, target_h = size
    src_h, src_w = frame.shape[:2]
    if target_w > src_w or target_h > src_h:
        interpolation = cv2.INTER_LANCZOS4
    else:
        interpolation = cv2.INTER_AREA
    return cv2.resize(frame, (target_w, target_h), interpolation=interpolation)

def create_general_frame(frame, output_width, output_height):
    """
    Creates a 'General Shot' frame: 
    - Background: Blurred zoom of original
    - Foreground: Original video scaled to fit width, centered vertically.
    """
    orig_h, orig_w = frame.shape[:2]
    
    # 1. Background: fill the entire 9:16 frame, then crop center.
    bg_scale = max(output_width / orig_w, output_height / orig_h)
    bg_w = int(orig_w * bg_scale)
    bg_h = int(orig_h * bg_scale)
    bg_resized = resize_frame(frame, (bg_w, bg_h))
    
    # Crop center of background.
    start_x = (bg_w - output_width) // 2
    start_y = (bg_h - output_height) // 2
    if start_x < 0: start_x = 0
    if start_y < 0: start_y = 0
    background = bg_resized[start_y:start_y+output_height, start_x:start_x+output_width]
    if background.shape[1] != output_width or background.shape[0] != output_height:
        background = resize_frame(background, (output_width, output_height))
        
    # Blur background
    background = cv2.GaussianBlur(background, (51, 51), 0)
    
    # 2. Foreground: contain the original frame without distortion.
    scale = min(output_width / orig_w, output_height / orig_h)
    fg_w = int(orig_w * scale)
    fg_h = int(orig_h * scale)
    foreground = resize_frame(frame, (fg_w, fg_h))
    
    # 3. Overlay
    y_offset = (output_height - fg_h) // 2
    x_offset = (output_width - fg_w) // 2
    
    # Clone background to avoid modifying it
    final_frame = background.copy()
    final_frame[y_offset:y_offset+fg_h, x_offset:x_offset+fg_w] = foreground
    
    return final_frame

def analyze_scenes_strategy(video_path, scenes):
    """
    Analyzes each scene to determine if it should be TRACK (Single person) or GENERAL (Group/Wide).
    Returns list of strategies corresponding to scenes.
    """
    cap = cv2.VideoCapture(video_path)
    strategies = []
    
    if not cap.isOpened():
        return ['TRACK'] * len(scenes)
        
    for start, end in tqdm(scenes, desc="   Analyzing Scenes"):
        # Sample 3 frames (start, middle, end)
        frames_to_check = [
            start.get_frames() + 5,
            int((start.get_frames() + end.get_frames()) / 2),
            end.get_frames() - 5
        ]
        
        face_counts = []
        for f_idx in frames_to_check:
            cap.set(cv2.CAP_PROP_POS_FRAMES, f_idx)
            ret, frame = cap.read()
            if not ret: continue
            
            # Detect faces
            candidates = detect_face_candidates(frame)
            face_counts.append(len(candidates))
            
        # Decision Logic
        if not face_counts:
            avg_faces = 0
        else:
            avg_faces = sum(face_counts) / len(face_counts)
            
        # Strategy:
        # 0 faces -> GENERAL (Landscape/B-roll)
        # 1 face -> TRACK
        # > 1.2 faces -> GENERAL (Group)
        
        if avg_faces > 1.2 or avg_faces < 0.5:
            strategies.append('GENERAL')
        else:
            strategies.append('TRACK')
            
    cap.release()
    return strategies

def detect_scenes(video_path):
    video = open_video(video_path)
    scene_manager = SceneManager()
    scene_manager.add_detector(ContentDetector())
    scene_manager.detect_scenes(video=video)
    scene_list = scene_manager.get_scene_list()
    fps = video.frame_rate
    return scene_list, fps

def get_video_resolution(video_path):
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise IOError(f"Could not open video file {video_path}")
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    return width, height

def _has_video_stream(video_path: str) -> bool:
    """
    Quick validation to ensure a file contains at least one decodable video stream.
    """
    try:
        probe_cmd = [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=codec_type,width,height",
            "-of", "csv=p=0",
            video_path,
        ]
        out = subprocess.check_output(probe_cmd, stderr=subprocess.DEVNULL).decode().strip()
        if not out:
            return False
        # Expected: "video,1080,1920"
        parts = out.split(",")
        if len(parts) < 3:
            return False
        if parts[0].strip() != "video":
            return False
        width = int(float(parts[1] or 0))
        height = int(float(parts[2] or 0))
        return width > 0 and height > 0
    except Exception:
        return False


def _get_video_codec(video_path: str) -> Optional[str]:
    try:
        probe_cmd = [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=codec_name",
            "-of", "default=nokey=1:noprint_wrappers=1",
            video_path,
        ]
        out = subprocess.check_output(probe_cmd, stderr=subprocess.DEVNULL).decode().strip().lower()
        return out or None
    except Exception:
        return None


def sanitize_filename(filename):
    """Remove invalid characters from filename."""
    filename = re.sub(r'[<>:"/\\|?*#]', '', filename)
    filename = filename.replace(' ', '_')
    return filename[:100]


def download_youtube_video(url, output_dir="."):
    """
    Downloads a YouTube video using yt-dlp.
    Returns the path to the downloaded video and the video title.
    """
    ytdlp_version = getattr(getattr(yt_dlp, "version", None), "__version__", "unknown")
    print(f"🔍 Debug: yt-dlp version: {ytdlp_version}")
    print("📥 Downloading video from YouTube...")
    step_start_time = time.time()
    os.makedirs(output_dir, exist_ok=True)

    cookies_env = os.environ.get("YOUTUBE_COOKIES")
    cookies_path = None
    if cookies_env:
        print("🍪 Found YOUTUBE_COOKIES env var, creating cookie file...")
        # Prefer /app/cookies.txt (Docker) but fall back to output_dir for non-Docker runs.
        _candidates = ['/app/cookies.txt', os.path.join(output_dir, 'cookies.txt')]
        _written = False
        for _candidate in _candidates:
            try:
                os.makedirs(os.path.dirname(_candidate) or '.', exist_ok=True)
                with open(_candidate, 'w') as f:
                    f.write(cookies_env)
                cookies_path = _candidate
                _written = True
                break
            except Exception:
                continue
        if not _written:
            print("⚠️ Failed to write cookies file to any candidate path. Proceeding without cookies.")
    else:
        print("⚠️ YOUTUBE_COOKIES env var not found.")

    _COMMON_YDL_OPTS = {
        'quiet': False,
        'verbose': False,
        'no_warnings': False,
        'noprogress': True,
        'cookiefile': cookies_path if cookies_path else None,
        'socket_timeout': 30,
        'retries': 10,
        'fragment_retries': 10,
        'nocheckcertificate': True,
        'cachedir': False,
        'http_headers': {
            'User-Agent': (
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                'AppleWebKit/537.36 (KHTML, like Gecko) '
                'Chrome/120.0.0.0 Safari/537.36'
            ),
        },
    }

    # Keep best-quality intent intact.
    format_selector = (
        'bestvideo[height>=2160]+bestaudio/'
        'bestvideo[height>=1440]+bestaudio/'
        'bestvideo[height>=1080]+bestaudio/'
        'bestvideo+bestaudio/'
        'best[height>=1080]/best'
    )

    # Fallback order: default first (yt-dlp adaptive), then explicit client combos.
    # NOTE: we intentionally avoid tv_embed (unsupported in latest yt-dlp).
    client_strategies = [
        {"name": "default", "extractor_args": None},
        {"name": "android+mweb+web", "extractor_args": {"youtube": {"player_client": ["android", "mweb", "web"]}}},
        {"name": "tv+web_embedded+android", "extractor_args": {"youtube": {"player_client": ["tv", "web_embedded", "android"]}}},
        {"name": "web_only", "extractor_args": {"youtube": {"player_client": ["web"]}}},
    ]

    def _resolve_downloaded_mp4(info_dict, output_dir_path):
        candidates = []

        requested_downloads = info_dict.get("requested_downloads", []) if isinstance(info_dict, dict) else []
        if isinstance(requested_downloads, list):
            for item in requested_downloads:
                if isinstance(item, dict):
                    fp = item.get("filepath")
                    if fp:
                        candidates.append(fp)

        for key in ("filepath", "_filename"):
            fp = info_dict.get(key) if isinstance(info_dict, dict) else None
            if fp:
                candidates.append(fp)

        video_id = str(info_dict.get("id") or "").strip() if isinstance(info_dict, dict) else ""
        if video_id:
            candidates.append(os.path.join(output_dir_path, f"{video_id}.mp4"))
            for name in os.listdir(output_dir_path):
                if name.startswith(video_id) and name.endswith(".mp4"):
                    candidates.append(os.path.join(output_dir_path, name))

        for raw_path in candidates:
            if not raw_path:
                continue
            base, ext = os.path.splitext(raw_path)
            mp4_guess = raw_path if ext.lower() == ".mp4" else f"{base}.mp4"
            if os.path.exists(mp4_guess) and os.path.getsize(mp4_guess) > 0:
                return mp4_guess
            if os.path.exists(raw_path) and raw_path.lower().endswith(".mp4") and os.path.getsize(raw_path) > 0:
                return raw_path

        mp4_files = [
            os.path.join(output_dir_path, f)
            for f in os.listdir(output_dir_path)
            if (
                f.lower().endswith(".mp4")
                and "_clip_" not in f
                and not f.endswith("_vertical.mp4")
            )
        ]
        if mp4_files:
            return max(mp4_files, key=os.path.getmtime)
        return None

    last_error = None

    for idx, strategy in enumerate(client_strategies, start=1):
        progress_state = {"last_bucket": -1, "last_unknown_mib": 0.0}

        def _progress_hook(d):
            status = d.get("status")
            if status == "downloading":
                downloaded = float(d.get("downloaded_bytes") or 0.0)
                total = float(d.get("total_bytes") or d.get("total_bytes_estimate") or 0.0)
                if total > 0:
                    pct = max(0.0, min(100.0, (downloaded / total) * 100.0))
                    bucket = int(pct // 2)  # log every ~2%
                    if bucket > progress_state["last_bucket"]:
                        print(f"[download] {pct:.1f}%")
                        progress_state["last_bucket"] = bucket
                else:
                    mib = downloaded / (1024 * 1024)
                    if mib - progress_state["last_unknown_mib"] >= 8.0:
                        print(f"[download] downloaded {mib:.1f}MiB")
                        progress_state["last_unknown_mib"] = mib
            elif status == "finished":
                print("[download] 100.0%")

        ydl_opts = {
            **_COMMON_YDL_OPTS,
            'format': format_selector,
            # Keep deterministic temporary naming without a metadata-only pre-extract.
            'outtmpl': os.path.join(output_dir, '%(id)s.%(ext)s'),
            'merge_output_format': 'mp4',
            'overwrites': True,
            'progress_hooks': [_progress_hook],
        }
        if strategy["extractor_args"]:
            ydl_opts['extractor_args'] = strategy["extractor_args"]

        try:
            print(f"🔁 Download strategy {idx}/{len(client_strategies)}: {strategy['name']}")
            ydl_params: Dict[str, Any] = dict(ydl_opts)
            with yt_dlp.YoutubeDL(cast(Any, ydl_params)) as ydl:
                info = ydl.extract_info(url, download=True)

            if not isinstance(info, dict):
                raise RuntimeError("yt-dlp returned no metadata after download")

            video_title = info.get("title", "youtube_video")
            sanitized_title = sanitize_filename(video_title) or str(info.get("id") or "youtube_video")
            downloaded_file = _resolve_downloaded_mp4(info, output_dir)

            if not downloaded_file:
                available_files = ", ".join(sorted(os.listdir(output_dir))) or "(empty)"
                raise FileNotFoundError(
                    "yt-dlp finished but downloaded MP4 was not found. "
                    f"Output dir contents: {available_files}"
                )

            final_file = os.path.join(output_dir, f"{sanitized_title}.mp4")
            if os.path.abspath(downloaded_file) != os.path.abspath(final_file):
                if os.path.exists(final_file):
                    os.remove(final_file)
                os.replace(downloaded_file, final_file)
                downloaded_file = final_file

            if not os.path.exists(downloaded_file) or os.path.getsize(downloaded_file) == 0:
                raise FileNotFoundError(f"Downloaded file invalid or empty: {downloaded_file}")

            step_end_time = time.time()
            print(f"✅ Video downloaded in {step_end_time - step_start_time:.2f}s: {downloaded_file}")
            return downloaded_file, sanitized_title
        except Exception as e:
            last_error = e
            print(f"⚠️ Strategy '{strategy['name']}' failed: {e}")
            if idx < len(client_strategies):
                print("↪️ Trying next client strategy...")

    # Final fail: print explicit guidance once.
    error_msg = f"""

❌ ================================================================= ❌
❌ FATAL ERROR: YOUTUBE DOWNLOAD FAILED
❌ ================================================================= ❌

REASON: All download client strategies failed.

👇 SOLUTION FOR USER 👇
---------------------------------------------------------------------
1. Download the video manually to your computer.
2. Use the 'Upload Video' tab in this app to process it.
---------------------------------------------------------------------

Technical Details: {str(last_error)}
"""
    print(error_msg, file=sys.stdout)
    print(error_msg, file=sys.stderr)
    sys.stdout.flush()
    sys.stderr.flush()
    time.sleep(0.5)
    if last_error:
        raise last_error
    raise RuntimeError("YouTube download failed with unknown error")

def process_video_to_vertical(input_video, final_output_video, source_duration_sec: float = 0.0):
    """
    Core logic to convert horizontal video to vertical using scene detection and Active Speaker Tracking (MediaPipe).
    """
    script_start_time = time.time()
    
    # Define temporary file paths based on the output name
    base_name = os.path.splitext(final_output_video)[0]
    temp_video_output = f"{base_name}_temp_video.mp4"
    temp_audio_output = f"{base_name}_temp_audio.aac"
    
    # Clean up previous temp files if they exist
    if os.path.exists(temp_video_output): os.remove(temp_video_output)
    if os.path.exists(temp_audio_output): os.remove(temp_audio_output)
    if os.path.exists(final_output_video): os.remove(final_output_video)

    print(f"🎬 Processing clip: {input_video}")
    print("   Step 1: Detecting scenes...")
    scenes, fps = detect_scenes(input_video)
    
    if not scenes:
        print("   ❌ No scenes were detected. Using full video as one scene.")
        # If scene detection fails or finds nothing, treat whole video as one scene
        cap = cv2.VideoCapture(input_video)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.release()
        from scenedetect import FrameTimecode
        scenes = [(FrameTimecode(0, fps), FrameTimecode(total_frames, fps))]

    print(f"   ✅ Found {len(scenes)} scenes.")

    print("\n   🧠 Step 2: Preparing Active Tracking...")
    original_width, original_height = get_video_resolution(input_video)
    cap_meta = cv2.VideoCapture(input_video)
    fps_meta = cap_meta.get(cv2.CAP_PROP_FPS) or 0
    frames_meta = cap_meta.get(cv2.CAP_PROP_FRAME_COUNT) or 0
    clip_duration_sec = (frames_meta / fps_meta) if fps_meta else 0
    cap_meta.release()

    profile_name, render_profile = get_render_profile(video_duration_sec=clip_duration_sec)
    OUTPUT_WIDTH, OUTPUT_HEIGHT = get_vertical_output_resolution(
        default_quality=render_profile["output_quality"]
    )
    print(
        f"   ⚙️ Profile: {profile_name} | preset={render_profile['ffmpeg_preset']} "
        f"crf={render_profile['ffmpeg_crf']}"
    )
    print(f"   📐 Source: {original_width}x{original_height} → Export: {OUTPUT_WIDTH}x{OUTPUT_HEIGHT} (9:16)")

    # Initialize Cameraman
    cameraman = SmoothedCameraman(OUTPUT_WIDTH, OUTPUT_HEIGHT, original_width, original_height)
    
    # --- New Strategy: Per-Scene Analysis ---
    print("\n   🤖 Step 3: Analyzing Scenes for Strategy (Single vs Group)...")
    scene_strategies = analyze_scenes_strategy(input_video, scenes)
    # scene_strategies is a list of 'TRACK' or 'General' corresponding to scenes
    
    print("\n   ✂️ Step 4: Processing video frames...")
    
    command = [
        'ffmpeg', '-y', '-f', 'rawvideo', '-vcodec', 'rawvideo',
        '-s', f'{OUTPUT_WIDTH}x{OUTPUT_HEIGHT}', '-pix_fmt', 'bgr24',
        '-r', str(fps), '-i', '-', '-c:v', 'libx264',
        '-preset', render_profile["ffmpeg_preset"],
        '-crf', render_profile["ffmpeg_crf"],
        *_ffmpeg_threads_args(),
        '-pix_fmt', 'yuv420p',
        '-movflags', '+faststart',
        '-an', temp_video_output
    ]

    ffmpeg_process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    cap = cv2.VideoCapture(input_video)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    
    frame_number = 0
    current_scene_index = 0
    
    # Pre-calculate scene boundaries
    scene_boundaries = []
    for s_start, s_end in scenes:
        scene_boundaries.append((s_start.get_frames(), s_end.get_frames()))

    # Global tracker for single-person shots
    speaker_tracker = SpeakerTracker(cooldown_frames=30)
    tracking_cfg = _resolve_tracking_config(
        source_duration_sec=source_duration_sec,
        clip_duration_sec=clip_duration_sec,
    )
    detect_interval = int(tracking_cfg["detect_interval"])
    face_detect_max_dim = int(tracking_cfg["face_detect_max_dim"])
    yolo_detect_max_dim = int(tracking_cfg["yolo_detect_max_dim"])
    yolo_interval_frames = int(tracking_cfg["yolo_interval_frames"])
    scene_warmup_frames = int(tracking_cfg["scene_warmup_frames"])
    no_face_yolo_trigger = int(tracking_cfg["no_face_yolo_trigger"])
    if tracking_cfg["long_video_auto_applied"]:
        print(
            "   ⚡ Long-video fast mode active "
            f"(source={tracking_cfg['source_duration_sec']:.0f}s, clip={tracking_cfg['clip_duration_sec']:.0f}s)"
        )
    print(
        f"   🎯 Tracking config: detect_every={detect_interval}f, "
        f"face_max_dim={face_detect_max_dim}, yolo_max_dim={yolo_detect_max_dim}, "
        f"yolo_every={yolo_interval_frames}f, scene_warmup={scene_warmup_frames}f, "
        f"no_face_yolo_trigger={no_face_yolo_trigger}"
    )
    last_yolo_frame = -10_000
    last_person_box = None
    consecutive_no_face = 0

    with tqdm(total=total_frames, desc="   Processing", file=sys.stdout) as pbar:
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            # Update Scene Index
            if current_scene_index < len(scene_boundaries):
                start_f, end_f = scene_boundaries[current_scene_index]
                if frame_number >= end_f and current_scene_index < len(scene_boundaries) - 1:
                    current_scene_index += 1
            
            # Determine Strategy for current frame based on scene
            current_strategy = scene_strategies[current_scene_index] if current_scene_index < len(scene_strategies) else 'TRACK'
            
            # Apply Strategy
            if current_strategy == 'GENERAL':
                # "Plano General" -> Blur Background + Fit Width
                output_frame = create_general_frame(frame, OUTPUT_WIDTH, OUTPUT_HEIGHT)
                
                # Reset cameraman/tracker so they don't drift while inactive
                cameraman.current_center_x = original_width / 2
                cameraman.target_center_x = original_width / 2
                last_person_box = None
                consecutive_no_face = 0
                
            else:
                # "Single Speaker" -> Track & Crop
                
                current_scene_start = scene_boundaries[current_scene_index][0]
                frames_since_scene_start = frame_number - current_scene_start
                scene_warmup_active = frames_since_scene_start <= scene_warmup_frames
                should_detect = (frame_number % detect_interval == 0) or scene_warmup_active

                # Detect every N frame for performance + a short warmup after each scene cut
                # to keep framing quality stable.
                if should_detect:
                    candidates = detect_face_candidates(frame, max_dim=face_detect_max_dim)
                    target_box = speaker_tracker.get_target(candidates, frame_number, original_width)
                    if target_box:
                        consecutive_no_face = 0
                        cameraman.update_target(target_box)
                    else:
                        consecutive_no_face += 1
                        person_box = None
                        yolo_due_to_interval = frame_number - last_yolo_frame >= yolo_interval_frames
                        yolo_due_to_misses = consecutive_no_face >= no_face_yolo_trigger
                        if yolo_due_to_interval or yolo_due_to_misses:
                            person_box = detect_person_yolo(frame, max_dim=yolo_detect_max_dim)
                            last_yolo_frame = frame_number
                            if person_box:
                                last_person_box = person_box
                                consecutive_no_face = 0
                        elif last_person_box and (frame_number - last_yolo_frame) <= (yolo_interval_frames * 2):
                            person_box = last_person_box
                        if person_box:
                            cameraman.update_target(person_box)

                # Snap camera on scene change to avoid panning from previous scene position
                is_scene_start = (frame_number == scene_boundaries[current_scene_index][0])
                
                x1, y1, x2, y2 = cameraman.get_crop_box(force_snap=is_scene_start)
                
                # Crop
                if y2 > y1 and x2 > x1:
                    cropped = frame[y1:y2, x1:x2]
                    output_frame = resize_frame(cropped, (OUTPUT_WIDTH, OUTPUT_HEIGHT))
                else:
                    output_frame = resize_frame(frame, (OUTPUT_WIDTH, OUTPUT_HEIGHT))

            if ffmpeg_process.stdin:
                ffmpeg_process.stdin.write(output_frame.tobytes())
            frame_number += 1
            pbar.update(1)
    
    if ffmpeg_process.stdin:
        ffmpeg_process.stdin.close()
    stderr_output = ffmpeg_process.stderr.read().decode() if ffmpeg_process.stderr else ""
    ffmpeg_process.wait()
    cap.release()

    if ffmpeg_process.returncode != 0:
        print("\n   ❌ FFmpeg frame processing failed.")
        print("   Stderr:", stderr_output)
        return False
    if frame_number <= 0:
        print("\n   ❌ No decodable frames were processed from input clip.")
        return False

    print("\n   🔊 Step 5: Extracting audio...")
    audio_extract_command = [
        'ffmpeg', '-y', '-i', input_video, '-vn',
        '-c:a', 'aac', '-b:a', render_profile["audio_bitrate"],
        *_ffmpeg_threads_args(),
        temp_audio_output
    ]
    try:
        subprocess.run(audio_extract_command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except subprocess.CalledProcessError:
        print("\n   ❌ Audio extraction failed (maybe no audio?). Proceeding without audio.")
        pass

    print("\n   ✨ Step 6: Merging...")
    if os.path.exists(temp_audio_output):
        merge_command = [
            'ffmpeg', '-y', '-i', temp_video_output, '-i', temp_audio_output,
            '-c:v', 'copy', '-c:a', 'copy',
            '-shortest',
            '-movflags', '+faststart',
            final_output_video
        ]
    else:
         merge_command = [
            'ffmpeg', '-y', '-i', temp_video_output,
            '-c:v', 'copy',
            '-movflags', '+faststart',
            final_output_video
        ]
        
    try:
        subprocess.run(merge_command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        print(f"   ✅ Clip saved to {final_output_video}")
    except subprocess.CalledProcessError as e:
        print("\n   ❌ Final merge failed.")
        print("   Stderr:", e.stderr.decode())
        return False
    if not _has_video_stream(final_output_video):
        print("\n   ❌ Final clip does not contain a valid video stream.")
        return False

    # Clean up temp files
    if os.path.exists(temp_video_output): os.remove(temp_video_output)
    if os.path.exists(temp_audio_output): os.remove(temp_audio_output)
    
    return True

_whisper_model_cache: dict = {}

def _get_whisper_model(model_size: str, device: str, compute_type: str, cpu_threads: int, num_workers: int):
    cache_key = f"{model_size}_{device}_{compute_type}_{cpu_threads}_{num_workers}"
    if cache_key not in _whisper_model_cache:
        from faster_whisper import WhisperModel
        _whisper_model_cache[cache_key] = WhisperModel(
            model_size, device=device, compute_type=compute_type,
            cpu_threads=cpu_threads, num_workers=num_workers
        )
    return _whisper_model_cache[cache_key]

def transcribe_video(video_path, source_duration_sec: float = 0.0):
    print("🎙️  Transcribing video with Faster-Whisper (Adaptive)...")
    whisper_cfg = _resolve_whisper_config(source_duration_sec=source_duration_sec)

    print(
        f"   Whisper config: profile={whisper_cfg['speed_profile']} ({whisper_cfg['profile_reason']}), "
        f"device={whisper_cfg['device']}, "
        f"model={whisper_cfg['model_size']}, beam={whisper_cfg['beam_size']}, "
        f"best_of={whisper_cfg['best_of']}, vad={whisper_cfg['vad_filter']}, "
        f"cond_prev={whisper_cfg['condition_on_previous_text']}, compute={whisper_cfg['compute_type']}, "
        f"cpu_threads={whisper_cfg['cpu_threads']}, workers={whisper_cfg['num_workers']}, "
        f"chunk={whisper_cfg['chunk_length']}s, language={whisper_cfg['language'] or 'auto'}"
    )

    device = whisper_cfg["device"]
    compute_type = whisper_cfg["compute_type"]

    try:
        model = _get_whisper_model(
            whisper_cfg["model_size"], device, compute_type,
            whisper_cfg["cpu_threads"], whisper_cfg["num_workers"],
        )
    except Exception as e:
        if device != "cpu":
            print(f"⚠️ Whisper init failed on device={device} ({e}). Falling back to CPU int8.")
            device = "cpu"
            compute_type = "int8"
            model = _get_whisper_model(
                whisper_cfg["model_size"], device, compute_type,
                whisper_cfg["cpu_threads"], whisper_cfg["num_workers"],
            )
        else:
            raise

    transcribe_kwargs = {
        "word_timestamps": True,
        "beam_size": whisper_cfg["beam_size"],
        "best_of": whisper_cfg["best_of"],
        "temperature": 0.0,
        "condition_on_previous_text": whisper_cfg["condition_on_previous_text"],
        "vad_filter": whisper_cfg["vad_filter"],
        "chunk_length": whisper_cfg["chunk_length"],
    }
    if whisper_cfg["language"]:
        transcribe_kwargs["language"] = whisper_cfg["language"]

    segments, info = model.transcribe(video_path, **transcribe_kwargs)
    
    print(f"   Detected language '{info.language}' with probability {info.language_probability:.2f}")
    
    # Convert to openai-whisper compatible format
    transcript_segments = []
    full_text = ""
    
    for segment in segments:
        # Print progress to keep user informed (and prevent timeouts feeling)
        print(f"   [{segment.start:.2f}s -> {segment.end:.2f}s] {segment.text}")
        
        seg_dict = {
            'text': segment.text,
            'start': segment.start,
            'end': segment.end,
            'words': []
        }
        
        if segment.words:
            for word in segment.words:
                cleaned_word = (word.word or "").strip()
                if not cleaned_word:
                    continue
                seg_dict['words'].append({
                    'word': cleaned_word,
                    'start': word.start,
                    'end': word.end,
                    'probability': word.probability
                })
        
        transcript_segments.append(seg_dict)
        full_text += segment.text + " "
        
    return {
        'text': full_text.strip(),
        'segments': transcript_segments,
        'language': info.language
    }

def _extract_words_for_prompt(transcript_result):
    words = []
    for segment in transcript_result['segments']:
        for word in segment.get('words', []):
            words.append({
                'w': word['word'],
                's': word['start'],
                'e': word['end']
            })
    return words

def _clean_model_json_text(text: str) -> str:
    if not isinstance(text, str):
        return "{}"

    cleaned = text.strip()
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:]
    elif cleaned.startswith("```"):
        cleaned = cleaned[3:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]

    cleaned = cleaned.strip()
    start_idx = cleaned.find("{")
    end_idx = cleaned.rfind("}")
    if start_idx != -1 and end_idx != -1 and end_idx >= start_idx:
        cleaned = cleaned[start_idx:end_idx + 1]

    return cleaned.strip()

def _safe_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _snap_time_to_word(words: List[Dict], target_sec: float, field: str, direction: int = 0, max_shift: float = 1.2) -> float:
    if not words:
        return target_sec

    best_time = None
    best_distance = None
    fallback_time = None
    fallback_distance = None

    for word in words:
        t = _safe_float(word.get(field))
        if t is None:
            continue

        distance = abs(t - target_sec)
        if fallback_distance is None or distance < fallback_distance:
            fallback_distance = distance
            fallback_time = t

        if direction < 0 and t > target_sec:
            continue
        if direction > 0 and t < target_sec:
            continue

        if best_distance is None or distance < best_distance:
            best_distance = distance
            best_time = t

    chosen = best_time if best_time is not None else fallback_time
    chosen_distance = best_distance if best_time is not None else fallback_distance
    if chosen is None or chosen_distance is None or chosen_distance > max_shift:
        return target_sec
    return float(chosen)


def _clip_overlap_ratio(a: Dict, b: Dict) -> float:
    a_start = float(a.get("start", 0.0))
    a_end = float(a.get("end", 0.0))
    b_start = float(b.get("start", 0.0))
    b_end = float(b.get("end", 0.0))
    inter = max(0.0, min(a_end, b_end) - max(a_start, b_start))
    if inter <= 0:
        return 0.0
    shorter = max(0.001, min(a_end - a_start, b_end - b_start))
    return inter / shorter


def get_source_display_info(video_path: str) -> Dict[str, Any]:
    """
    Use ffprobe to read raw stream dimensions + rotation metadata and compute
    the actual display orientation. Returns a dict with:
      raw_width, raw_height, rotation, display_width, display_height, is_display_portrait
    Falls back to OpenCV raw dimensions (rotation=0) on any ffprobe error.
    """
    try:
        cmd = [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries",
            "stream=width,height:stream_tags=rotate:stream_side_data=rotation",
            "-of", "json",
            video_path,
        ]
        out = subprocess.check_output(cmd, stderr=subprocess.DEVNULL).decode()
        data = json.loads(out)
        stream = (data.get("streams") or [{}])[0]

        raw_width = int(stream.get("width") or 0)
        raw_height = int(stream.get("height") or 0)

        rotation = 0
        tags = stream.get("tags") or {}
        if "rotate" in tags:
            try:
                rotation = int(float(tags["rotate"]))
            except (ValueError, TypeError):
                pass
        for sd in (stream.get("side_data_list") or []):
            if "rotation" in sd:
                try:
                    rotation = int(float(sd["rotation"]))
                    break
                except (ValueError, TypeError):
                    pass

        if abs(rotation) % 180 == 90:
            display_width, display_height = raw_height, raw_width
        else:
            display_width, display_height = raw_width, raw_height

        is_display_portrait = (
            display_width > 0 and display_height > 0
            and display_width / display_height <= 0.7
        )
        return {
            "raw_width": raw_width,
            "raw_height": raw_height,
            "rotation": rotation,
            "display_width": display_width,
            "display_height": display_height,
            "is_display_portrait": is_display_portrait,
        }
    except Exception as exc:
        print(f"⚠️ get_source_display_info fallback (ffprobe error): {exc}")
        try:
            cap = cv2.VideoCapture(video_path)
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            cap.release()
            return {
                "raw_width": w, "raw_height": h, "rotation": 0,
                "display_width": w, "display_height": h,
                "is_display_portrait": (w > 0 and h > 0 and w / h <= 0.7),
            }
        except Exception:
            return {
                "raw_width": 0, "raw_height": 0, "rotation": 0,
                "display_width": 0, "display_height": 0,
                "is_display_portrait": False,
            }


def export_portrait_clip_preserve_orientation(
    input_video: str,
    output_video: str,
    start: float,
    end: float,
    render_profile: Dict[str, Any],
) -> bool:
    """
    Export a clip from a portrait source (already 9:16 with rotation metadata).
    ffmpeg autorotate is enabled by default, so it corrects the raw pixel layout
    transparently. We scale/pad to 1080x1920 and strip any leftover rotation tag
    so downstream tools see a clean vertical file.
    """
    threads_args = _ffmpeg_threads_args()
    vf = (
        "scale=1080:1920:force_original_aspect_ratio=decrease,"
        "pad=1080:1920:(ow-iw)/2:(oh-ih)/2,"
        "setsar=1"
    )
    cmd = [
        "ffmpeg", "-y",
        "-ss", str(round(start, 3)),
        "-to", str(round(end, 3)),
        "-i", input_video,
        "-vf", vf,
        "-c:v", "libx264",
        "-crf", render_profile["ffmpeg_crf"],
        "-preset", render_profile["ffmpeg_preset"],
        *threads_args,
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", render_profile["audio_bitrate"],
        "-movflags", "+faststart",
        "-metadata:s:v:0", "rotate=0",
        output_video,
    ]
    result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if result.returncode != 0:
        print(f"   ❌ Portrait export failed: {result.stderr.decode(errors='ignore')[:400]}")
        return False

    # Validate output dimensions and confirm no rotation metadata remains.
    try:
        probe_cmd = [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries",
            "stream=width,height:stream_side_data=rotation:stream_tags=rotate",
            "-of", "json",
            output_video,
        ]
        probe_data = json.loads(
            subprocess.check_output(probe_cmd, stderr=subprocess.DEVNULL).decode()
        )
        out_stream = (probe_data.get("streams") or [{}])[0]
        out_w = int(out_stream.get("width") or 0)
        out_h = int(out_stream.get("height") or 0)

        if out_w != DEFAULT_VERTICAL_WIDTH or out_h != DEFAULT_VERTICAL_HEIGHT:
            print(
                f"   ⚠️ Portrait export unexpected dims: {out_w}x{out_h} "
                f"(expected {DEFAULT_VERTICAL_WIDTH}x{DEFAULT_VERTICAL_HEIGHT})"
            )

        leftover_rot = 0
        for sd in (out_stream.get("side_data_list") or []):
            if "rotation" in sd:
                try:
                    leftover_rot = int(float(sd["rotation"]))
                except (ValueError, TypeError):
                    pass
        rotate_tag = 0
        try:
            rotate_tag = int(float((out_stream.get("tags") or {}).get("rotate", 0)))
        except (ValueError, TypeError):
            pass

        if leftover_rot != 0 or rotate_tag != 0:
            print(
                f"   ⚠️ Portrait export still has rotation metadata: "
                f"side_data={leftover_rot}, tag={rotate_tag}"
            )
        else:
            print(f"   ✅ Portrait clip validated: {out_w}x{out_h}, no rotation metadata")

        return out_w > 0 and out_h > 0
    except Exception as exc:
        print(f"   ⚠️ Portrait export validation error: {exc}")
        return os.path.exists(output_video) and os.path.getsize(output_video) > 0


def _snap_to_audio_silence(
    video_path: str,
    target_sec: float,
    window_sec: float = 1.5,
    silence_threshold_db: float = -35.0,
    min_silence_dur: float = 0.12,
) -> float:
    """
    Find the nearest audio silence point to target_sec within ±window_sec.
    Uses ffmpeg silencedetect on a tight window around the target timestamp.
    Returns the original target_sec if no silence is found or on any error.
    """
    probe_start = max(0.0, target_sec - window_sec)
    probe_end = target_sec + window_sec
    cmd = [
        "ffmpeg", "-y",
        "-ss", str(round(probe_start, 3)),
        "-to", str(round(probe_end, 3)),
        "-i", video_path,
        "-af", f"silencedetect=n={silence_threshold_db}dB:d={min_silence_dur}",
        "-vn", "-f", "null", "-",
    ]
    try:
        result = subprocess.run(
            cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=15
        )
        stderr = result.stderr.decode(errors="ignore")
        silence_points: List[float] = []
        for match in re.finditer(r"silence_(start|end):\s*([\d.]+)", stderr):
            rel_t = float(match.group(2))
            silence_points.append(probe_start + rel_t)
        if not silence_points:
            return target_sec
        nearest = min(silence_points, key=lambda t: abs(t - target_sec))
        if abs(nearest - target_sec) <= window_sec:
            return round(nearest, 3)
        return target_sec
    except Exception:
        return target_sec


def _refine_clip_boundaries_with_silence(
    clips_data: Dict,
    video_path: str,
    window_sec: float = 1.5,
) -> Dict:
    """
    After AI picks clip timestamps, snap start/end to nearest audio silence
    within ±window_sec so clips never begin or end mid-word.
    Runs silencedetect once per boundary (2 calls per clip, fast on short windows).
    """
    shorts = clips_data.get("shorts")
    if not isinstance(shorts, list) or not shorts:
        return clips_data

    if os.getenv("SHORTS_SILENCE_SNAP", "true").lower() not in ("1", "true", "yes"):
        return clips_data

    print("🔇 Silence-snapping clip boundaries...")
    for clip in shorts:
        original_start = float(clip.get("start", 0.0))
        original_end = float(clip.get("end", original_start + 30.0))

        snapped_start = _snap_to_audio_silence(video_path, original_start, window_sec)
        snapped_end = _snap_to_audio_silence(video_path, original_end, window_sec)

        # Sanity: must preserve minimum clip length
        if snapped_end - snapped_start >= 12.0:
            if snapped_start != original_start or snapped_end != original_end:
                print(
                    f"   🔇 [{original_start:.2f}→{snapped_start:.2f}s | "
                    f"{original_end:.2f}→{snapped_end:.2f}s]"
                )
            clip["start"] = round(snapped_start, 3)
            clip["end"] = round(snapped_end, 3)

    clips_data["shorts"] = shorts
    return clips_data


def _compute_audio_energy_score(video_path: str, start: float, end: float) -> int:
    """
    Compute audio energy score 0-100 for a clip segment via ffmpeg volumedetect.
    Maps mean_volume [-50 dB .. -5 dB] → [0 .. 100]. Returns 50 on error.
    """
    try:
        cmd = [
            "ffmpeg", "-y",
            "-ss", str(round(start, 3)),
            "-to", str(round(end, 3)),
            "-i", video_path,
            "-af", "volumedetect",
            "-vn", "-f", "null", "-",
        ]
        result = subprocess.run(
            cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=30
        )
        stderr = result.stderr.decode(errors="ignore")
        mean_match = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", stderr)
        if mean_match:
            mean_db = float(mean_match.group(1))
            # [-50, -5] → [0, 100]; below -50 → 0, above -5 → 100
            score = int(max(0.0, min(100.0, (mean_db + 50.0) / 45.0 * 100.0)))
            return score
    except Exception:
        pass
    return 50


def _compute_visual_hook_score(
    video_path: str,
    start: float,
    end: float,
    sample_count: int = 6,
) -> int:
    """
    Score visual hook quality of the first 3 seconds of a clip (0-100).
    Samples frames and combines face-prominence ratio + Laplacian sharpness.
    Uses the already-loaded global MediaPipe face_detection instance.
    """
    hook_end = min(start + 3.0, end)
    span = hook_end - start
    step = span / max(1, sample_count - 1) if sample_count > 1 else 0.0

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return 50
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0

    scores: List[int] = []
    for i in range(sample_count):
        t = start + i * step
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps))
        ret, frame = cap.read()
        if not ret or frame is None:
            continue
        try:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            det_result = _get_face_detection().process(rgb)
            face_score = 0
            if det_result.detections:
                largest = max(
                    det_result.detections,
                    key=lambda d: (
                        d.location_data.relative_bounding_box.width
                        * d.location_data.relative_bounding_box.height
                    ),
                )
                bb = largest.location_data.relative_bounding_box
                face_ratio = bb.width * bb.height  # fraction of frame area
                face_score = min(100, int(face_ratio / 0.15 * 100))
        except Exception:
            face_score = 0
        # Sharpness via Laplacian variance
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        sharpness = min(100, int(cv2.Laplacian(gray, cv2.CV_64F).var() / 5.0))
        scores.append(int(face_score * 0.7 + sharpness * 0.3))
    cap.release()
    return int(sum(scores) / len(scores)) if scores else 50


def _enrich_clips_with_av_scores(clips_data: Dict, video_path: str) -> Dict:
    """
    Enrich each clip's score_breakdown with computed audio_energy and
    visual_hook_score, then recalculate total_score:
      total = 0.60 * ai_total + 0.20 * audio_energy + 0.20 * visual_hook_score
    Called after get_viral_clips() and _normalize_clips_result() have run.
    """
    shorts = clips_data.get("shorts")
    if not isinstance(shorts, list) or not shorts:
        return clips_data

    if os.getenv("SHORTS_AV_SCORING", "true").lower() not in ("1", "true", "yes"):
        return clips_data

    print("🎵 Computing audio+visual scores for clips...")
    for clip in shorts:
        start = float(clip.get("start", 0.0))
        end = float(clip.get("end", start + 30.0))

        audio_energy = _compute_audio_energy_score(video_path, start, end)
        visual_hook = _compute_visual_hook_score(video_path, start, end)

        sb = clip.get("score_breakdown")
        if not isinstance(sb, dict):
            sb = {}

        ai_total = 0.0
        try:
            ai_total = float(sb.get("total_score") or 0.0)
        except (ValueError, TypeError):
            pass

        new_total = max(0, min(100, int(round(
            ai_total * 0.60 + audio_energy * 0.20 + visual_hook * 0.20
        ))))

        sb["audio_energy"] = audio_energy
        sb["visual_hook_score"] = visual_hook
        sb["total_score"] = new_total
        clip["score_breakdown"] = sb
        print(
            f"   📊 [{start:.1f}s-{end:.1f}s] "
            f"ai_base={ai_total:.0f} audio={audio_energy} visual={visual_hook} → total={new_total}"
        )

    clips_data["shorts"] = shorts
    return clips_data


def _extract_best_thumbnail_frame(
    clip_video_path: str,
    output_path: str,
    sample_count: int = 12,
) -> bool:
    """
    Extract the best thumbnail frame from a rendered clip.
    Scores each sampled frame by face prominence (MediaPipe) + sharpness (Laplacian).
    Saves the winner as JPEG. Returns True on success.
    """
    cap = cv2.VideoCapture(clip_video_path)
    if not cap.isOpened():
        return False
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total_frames <= 0:
        cap.release()
        return False
    duration = total_frames / fps
    step = duration / max(1, sample_count + 1)

    best_frame = None
    best_score = -1.0

    for i in range(1, sample_count + 1):
        t = i * step
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps))
        ret, frame = cap.read()
        if not ret or frame is None:
            continue
        try:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            det_result = _get_face_detection().process(rgb)
            face_score = 0
            if det_result.detections:
                largest = max(
                    det_result.detections,
                    key=lambda d: (
                        d.location_data.relative_bounding_box.width
                        * d.location_data.relative_bounding_box.height
                    ),
                )
                bb = largest.location_data.relative_bounding_box
                face_score = min(100, int(bb.width * bb.height / 0.15 * 100))
        except Exception:
            face_score = 0
        # Sharpness
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        sharpness = min(100, int(cv2.Laplacian(gray, cv2.CV_64F).var() / 5.0))
        score = face_score * 0.7 + sharpness * 0.3
        if score > best_score:
            best_score = score
            best_frame = frame.copy()

    cap.release()
    if best_frame is not None:
        cv2.imwrite(output_path, best_frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        return True
    return False


def _localized_clip_defaults(language_code: Optional[str]):
    lang = str(language_code or "").lower()
    if lang.startswith("id"):
        return {
            "hook": "Tunggu bagian ini",
            "cta": "Follow dan komentar CLIP untuk versi lengkap.",
        }
    if lang.startswith("es"):
        return {
            "hook": "Espera esta parte",
            "cta": "Sígueme y comenta CLIP para la versión completa.",
        }
    if lang.startswith("pt"):
        return {
            "hook": "Espera essa parte",
            "cta": "Me siga e comente CLIP para a versão completa.",
        }
    return {
        "hook": "Wait for this part",
        "cta": "Follow and comment CLIP for full workflow.",
    }


def _normalize_clip_metadata(clip: Dict, index: int, language_code: Optional[str] = None) -> Dict:
    normalized = dict(clip)
    localized = _localized_clip_defaults(language_code)
    title = str(normalized.get("video_title_for_youtube_short") or "").strip()
    if not title:
        title = f"Viral Clip Part {index + 1}"
    normalized["video_title_for_youtube_short"] = title[:100]

    hook = str(normalized.get("viral_hook_text") or "").strip()
    if not hook:
        hook = localized["hook"]
    hook_words = hook.split()
    normalized["viral_hook_text"] = " ".join(hook_words[:10]) if hook_words else localized["hook"]

    cta = localized["cta"]
    tiktok_desc = str(normalized.get("video_description_for_tiktok") or "").strip()
    instagram_desc = str(normalized.get("video_description_for_instagram") or "").strip()
    normalized["video_description_for_tiktok"] = tiktok_desc or cta
    normalized["video_description_for_instagram"] = instagram_desc or normalized["video_description_for_tiktok"]
    normalized = normalize_clip_scoring(normalized)
    normalized = ensure_hook_variants(normalized)
    return normalized


def _build_fallback_shorts(transcript_result: Dict, video_duration: float, max_shorts: int) -> List[Dict]:
    duration = float(video_duration or 0.0)
    if duration <= 1.0:
        return []

    min_clip_len, max_clip_len = _resolve_clip_duration_bounds()

    words = _extract_words_for_prompt(transcript_result) if transcript_result else []
    word_times = []
    for w in words:
        t = _safe_float(w.get("s"))
        if t is not None:
            word_times.append(t)
    word_times.sort()
    target_clip_len = duration / max(1, max_shorts)
    clip_len = min(max_clip_len, max(min_clip_len, target_clip_len))
    clip_len = min(clip_len, duration)
    max_start = max(0.0, duration - clip_len)

    candidates = []

    def _hook_score(text: str) -> float:
        if not text:
            return 0.0
        t = text.lower()
        score = 0.0
        keywords = (
            "kenapa", "bagaimana", "rahasia", "ternyata", "jangan", "harus", "paling",
            "masalah", "solusi", "fakta", "mitos", "bahaya", "viral", "wow",
            "why", "how", "secret", "truth", "mistake", "warning", "must", "never"
        )
        for kw in keywords:
            if kw in t:
                score += 1.0
        if "?" in text:
            score += 1.2
        if "!" in text:
            score += 0.8
        if any(ch.isdigit() for ch in text):
            score += 0.6
        return score

    segments = transcript_result.get("segments", []) if isinstance(transcript_result, dict) else []
    for seg in segments:
        try:
            s_start = float(seg.get("start", 0.0))
            s_end = float(seg.get("end", s_start))
        except Exception:
            continue
        if s_end <= s_start:
            continue
        seg_mid = (s_start + s_end) / 2.0
        st = max(0.0, min(max_start, seg_mid - (clip_len * 0.32)))
        en = min(duration, st + clip_len)
        seg_words = seg.get("words", []) if isinstance(seg.get("words"), list) else []
        seg_density = len(seg_words) / max(1.0, (s_end - s_start))
        score = (seg_density * 1.8) + _hook_score(str(seg.get("text") or ""))
        candidates.append((score, st, en))
    if word_times:
        step = max(3.0, min(8.0, clip_len / 4.0))
        cursor = 0.0
        while cursor <= max_start + 1e-6:
            wnd_end = cursor + clip_len
            count = 0
            for t in word_times:
                if t < cursor:
                    continue
                if t > wnd_end:
                    break
                count += 1
            density = count / max(1.0, clip_len)
            candidates.append((density, cursor, wnd_end))
            cursor += step

    if not candidates:
        if max_start <= 0.0:
            starts = [0.0]
        else:
            slots = min(max_shorts, max(1, int(duration // clip_len)))
            starts = np.linspace(0.0, max_start, num=slots, endpoint=True).tolist()
        for st in starts:
            candidates.append((0.0, float(st), min(duration, float(st) + clip_len)))

    candidates.sort(key=lambda x: x[0], reverse=True)

    selected = []
    for _, start, end in candidates:
        candidate = {"start": round(float(start), 3), "end": round(float(end), 3)}
        if any(_clip_overlap_ratio(candidate, prev) >= 0.80 for prev in selected):
            continue
        selected.append(candidate)
        if len(selected) >= max_shorts:
            break

    language_code = None
    if isinstance(transcript_result, dict):
        language_code = transcript_result.get("language")
    return [_normalize_clip_metadata(c, idx, language_code=language_code) for idx, c in enumerate(selected)]


def _normalize_clips_result(result_json, transcript_result, video_duration):
    if not isinstance(result_json, dict):
        result_json = {}

    words = _extract_words_for_prompt(transcript_result) if transcript_result else []
    shorts = result_json.get("shorts")
    shorts = shorts if isinstance(shorts, list) else []

    normalized_clips = []
    duration = float(video_duration or 0.0)
    min_clip_len, max_clip_len = _resolve_clip_duration_bounds()
    language_code = transcript_result.get("language") if isinstance(transcript_result, dict) else None

    for raw_clip in shorts:
        if not isinstance(raw_clip, dict):
            continue

        start = _safe_float(raw_clip.get("start"))
        end = _safe_float(raw_clip.get("end"))
        if start is None or end is None:
            continue

        if duration > 0:
            start = max(0.0, min(start, duration))
            end = max(0.0, min(end, duration))
        if end <= start:
            continue

        # Keep clips in valid short-form duration range.
        center = (start + end) / 2.0
        clip_duration = end - start
        if clip_duration < min_clip_len:
            half = min_clip_len / 2.0
            start = center - half
            end = center + half
        elif clip_duration > max_clip_len:
            half = max_clip_len / 2.0
            start = center - half
            end = center + half

        if duration > 0:
            if start < 0:
                end = min(duration, end + abs(start))
                start = 0.0
            if end > duration:
                shift = end - duration
                start = max(0.0, start - shift)
                end = duration

        start = max(0.0, start)
        end = max(start + 0.3, end)
        if duration > 0:
            end = min(duration, end)

        snapped_start = _snap_time_to_word(words, start, "s", direction=-1, max_shift=1.0)
        snapped_end = _snap_time_to_word(words, end, "e", direction=1, max_shift=1.0)
        if snapped_end > snapped_start and (snapped_end - snapped_start) >= 12.0:
            start, end = snapped_start, snapped_end

        clip_payload = dict(raw_clip)
        clip_payload["start"] = round(float(start), 3)
        clip_payload["end"] = round(float(end), 3)
        clip_payload = _normalize_clip_metadata(
            clip_payload,
            len(normalized_clips),
            language_code=language_code,
        )

        if any(_clip_overlap_ratio(clip_payload, existing) >= 0.40 for existing in normalized_clips):
            continue
        normalized_clips.append(clip_payload)

    if normalized_clips:
        normalized_clips = _select_dynamic_shorts(
            clips=normalized_clips,
            video_duration=duration,
        )

    if not normalized_clips:
        print("⚠️ AI clip timestamps invalid/empty. Building fallback clips from transcript density.")
        cfg = _resolve_clip_count_config()
        normalized_clips = _build_fallback_shorts(
            transcript_result=transcript_result,
            video_duration=duration,
            max_shorts=cfg.max_per_job,
        )
        normalized_clips = _select_dynamic_shorts(
            clips=normalized_clips,
            video_duration=duration,
            min_required=cfg.min_per_job,
        )

    result_json["shorts"] = normalized_clips
    return result_json


def _clip_transcript_snippet(transcript_result: Dict, start_sec: float, end_sec: float, max_chars: int = 900) -> str:
    if not isinstance(transcript_result, dict):
        return ""
    pieces: List[str] = []
    for seg in transcript_result.get("segments", []):
        try:
            s = float(seg.get("start", 0.0))
            e = float(seg.get("end", s))
        except Exception:
            continue
        if e <= start_sec or s >= end_sec:
            continue
        t = str(seg.get("text") or "").strip()
        if t:
            pieces.append(t)
    text = " ".join(pieces).strip()
    if len(text) > max_chars:
        text = text[:max_chars].rstrip() + "..."
    return text


def _second_pass_rewrite_shorts(
    clips_data: Dict,
    transcript_result: Dict,
    provider: str,
    video_duration: float,
) -> Dict:
    if not isinstance(clips_data, dict):
        return clips_data
    shorts = clips_data.get("shorts")
    if not isinstance(shorts, list) or not shorts:
        return clips_data
    if os.getenv("CLIP_SECOND_PASS_REWRITE", "true").lower() not in ("1", "true", "yes"):
        return clips_data

    provider_norm = (provider or DEFAULT_AI_PROVIDER).strip().lower()
    if provider_norm not in ("gemini", "openai", "qwen"):
        provider_norm = DEFAULT_AI_PROVIDER

    language_code = transcript_result.get("language") if isinstance(transcript_result, dict) else "id"
    payload = []
    for i, clip in enumerate(shorts):
        if not isinstance(clip, dict):
            continue
        start = float(clip.get("start", 0.0))
        end = float(clip.get("end", start))
        payload.append({
            "index": i,
            "start": round(start, 3),
            "end": round(end, 3),
            "snippet": _clip_transcript_snippet(transcript_result, start, end),
            "current_title": str(clip.get("video_title_for_youtube_short") or ""),
            "current_tiktok": str(clip.get("video_description_for_tiktok") or ""),
            "current_instagram": str(clip.get("video_description_for_instagram") or ""),
            "current_hook": str(clip.get("viral_hook_text") or ""),
        })

    rewrite_prompt = (
        "Rewrite ONLY the marketing copy for each clip. Keep timestamps unchanged.\n"
        f"Transcript language hint: {language_code}. Use the same language as each snippet.\n"
        "Rules:\n"
        "- title: specific, compelling, no generic 'Viral Clip Part X', max 90 chars\n"
        "- hook: max 8 words, punchy opening overlay\n"
        "- tiktok/instagram caption: concise 1-2 lines with natural CTA, no spammy emojis\n"
        "- Must stay faithful to snippet meaning. No fabricated claims.\n"
        "Return JSON only with schema:\n"
        "{\"shorts\":[{\"index\":0,\"video_title_for_youtube_short\":\"...\","
        "\"video_description_for_tiktok\":\"...\",\"video_description_for_instagram\":\"...\","
        "\"viral_hook_text\":\"...\"}]}\n"
        f"VIDEO_DURATION_SECONDS={video_duration}\n"
        f"INPUT={json.dumps(payload, ensure_ascii=False)}"
    )

    try:
        if provider_norm == "gemini":
            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key:
                return clips_data
            model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
            client = genai.Client(api_key=api_key)
            response = client.models.generate_content(model=model_name, contents=rewrite_prompt)
            parsed = json.loads(_clean_model_json_text(str(getattr(response, "text", "") or "")))
        else:
            if OpenAI is None:
                return clips_data
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                return clips_data
            if provider_norm == "qwen":
                model_name = os.getenv("QWEN_MODEL", os.getenv("OPENAI_MODEL", "qwen-plus"))
                base_url = os.getenv("QWEN_BASE_URL", os.getenv("OPENAI_BASE_URL", "")).strip()
            else:
                model_name = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
                base_url = os.getenv("OPENAI_BASE_URL", "").strip()
            client_kwargs: Dict[str, Any] = {"api_key": api_key}
            if base_url:
                client_kwargs["base_url"] = base_url
            client = OpenAI(**client_kwargs)
            resp = client.chat.completions.create(
                model=model_name,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": "Return only valid JSON."},
                    {"role": "user", "content": rewrite_prompt},
                ],
            )
            content = (resp.choices[0].message.content or "") if resp and resp.choices else ""
            parsed = json.loads(_clean_model_json_text(str(content)))

        rewritten = parsed.get("shorts") if isinstance(parsed, dict) else None
        if not isinstance(rewritten, list):
            return clips_data

        for item in rewritten:
            if not isinstance(item, dict):
                continue
            idx = item.get("index")
            if not isinstance(idx, int) or idx < 0 or idx >= len(shorts):
                continue
            base = dict(shorts[idx])
            if item.get("video_title_for_youtube_short"):
                base["video_title_for_youtube_short"] = str(item["video_title_for_youtube_short"]).strip()[:100]
            if item.get("video_description_for_tiktok"):
                base["video_description_for_tiktok"] = str(item["video_description_for_tiktok"]).strip()
            if item.get("video_description_for_instagram"):
                base["video_description_for_instagram"] = str(item["video_description_for_instagram"]).strip()
            if item.get("viral_hook_text"):
                base["viral_hook_text"] = " ".join(str(item["viral_hook_text"]).strip().split()[:10])
            shorts[idx] = _normalize_clip_metadata(base, idx, language_code=language_code)

        clips_data["shorts"] = shorts
        print(f"✨ Second-pass rewrite applied to {len(shorts)} clips.")
        return clips_data
    except Exception as e:
        print(f"⚠️ Second-pass rewrite skipped: {e}")
        return clips_data


def _load_json_file(path: str):
    try:
        if path and os.path.exists(path):
            with open(path, "r") as f:
                return json.load(f)
    except Exception:
        return None
    return None


def _save_json_file(path: str, payload: dict):
    try:
        if os.path.exists(path):
            shutil.copy2(path, f"{path}.bak")
        with open(path, "w") as f:
            json.dump(payload, f, indent=2)
    except Exception:
        pass


def _pick_resume_source_video(output_dir: str) -> str:
    candidates = []
    for name in os.listdir(output_dir):
        if not name.lower().endswith(".mp4"):
            continue
        if "_clip_" in name or name.startswith("temp_") or "_vertical" in name or name.startswith("final_") or name.startswith("subtitled_"):
            continue
        p = os.path.join(output_dir, name)
        try:
            candidates.append((os.path.getsize(p), p))
        except Exception:
            pass
    if not candidates:
        return ""
    candidates.sort(reverse=True)
    return candidates[0][1]

def get_viral_clips_gemini(transcript_result, video_duration, allow_local_fallback: bool = True):
    print("🤖  Analyzing with Gemini...")

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY")

    client = genai.Client(api_key=api_key)
    model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    print(f"🤖  Initializing Gemini with model: {model_name}")

    clip_cfg = _resolve_clip_count_config()
    words = _extract_words_for_prompt(transcript_result)
    prompt = GEMINI_PROMPT_TEMPLATE.format(
        max_shorts=clip_cfg.max_per_job,
        video_duration=video_duration,
        transcript_text=json.dumps(transcript_result['text']),
        words_json=json.dumps(words)
    )

    try:
        response = client.models.generate_content(
            model=model_name,
            contents=prompt
        )

        # --- Cost Calculation (Gemini) ---
        try:
            usage = response.usage_metadata
            if usage:
                # Gemini 2.5 Flash Pricing (Dec 2025)
                input_price_per_million = 0.10
                output_price_per_million = 0.40

                prompt_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
                output_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)

                input_cost = (prompt_tokens / 1_000_000) * input_price_per_million
                output_cost = (output_tokens / 1_000_000) * output_price_per_million
                total_cost = input_cost + output_cost

                cost_analysis = {
                    "provider": "gemini",
                    "input_tokens": prompt_tokens,
                    "output_tokens": output_tokens,
                    "input_cost": input_cost,
                    "output_cost": output_cost,
                    "total_cost": total_cost,
                    "model": model_name
                }

                print(f"💰 Token Usage ({model_name}):")
                print(f"   - Input Tokens: {prompt_tokens} (${input_cost:.6f})")
                print(f"   - Output Tokens: {output_tokens} (${output_cost:.6f})")
                print(f"   - Total Estimated Cost: ${total_cost:.6f}")
            else:
                cost_analysis = None
        except Exception as e:
            print(f"⚠️ Could not calculate Gemini cost: {e}")
            cost_analysis = None
        # ------------------------

        cleaned = _clean_model_json_text(str(getattr(response, "text", "") or ""))
        result_json = json.loads(cleaned)
        result_json = _normalize_clips_result(
            result_json,
            transcript_result=transcript_result,
            video_duration=video_duration,
        )

        if cost_analysis:
            result_json['cost_analysis'] = cost_analysis

        return result_json
    except Exception as e:
        print(f"❌ Gemini Error: {e}")
        if not allow_local_fallback:
            raise
        fallback = _normalize_clips_result(
            {},
            transcript_result=transcript_result,
            video_duration=video_duration,
        )
        if fallback.get("shorts"):
            print("♻️ Gemini fallback: using deterministic transcript-based clip selection.")
            return fallback
        return None

def get_viral_clips_openai(transcript_result, video_duration, provider_label: str = "openai", allow_local_fallback: bool = True):
    provider_label = str(provider_label or "openai").lower().strip()
    provider_name = "Qwen" if provider_label == "qwen" else "OpenAI"
    print(f"🤖  Analyzing with {provider_name}...")

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("Missing OPENAI_API_KEY")

    if OpenAI is None:
        raise RuntimeError("Missing openai package")

    if provider_label == "qwen":
        model_name = os.getenv("QWEN_MODEL", os.getenv("OPENAI_MODEL", "qwen-plus"))
        base_url = os.getenv("QWEN_BASE_URL", os.getenv("OPENAI_BASE_URL", "")).strip()
    else:
        model_name = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        base_url = os.getenv("OPENAI_BASE_URL", "").strip()

    client_kwargs: Dict[str, Any] = {"api_key": api_key}
    if base_url:
        client_kwargs["base_url"] = base_url
    client = OpenAI(**client_kwargs)

    clip_cfg = _resolve_clip_count_config()
    words = _extract_words_for_prompt(transcript_result)
    prompt = GEMINI_PROMPT_TEMPLATE.format(
        max_shorts=clip_cfg.max_per_job,
        video_duration=video_duration,
        transcript_text=json.dumps(transcript_result['text']),
        words_json=json.dumps(words)
    )

    system_prompt = (
        "You are a senior short-form video editor. "
        "Return ONLY valid JSON that strictly follows the requested schema."
    )

    try:
        try:
            response = client.chat.completions.create(
                model=model_name,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
            )
        except Exception as rf_error:
            print(f"⚠️ OpenAI JSON mode failed ({rf_error}). Retrying without response_format...")
            response = client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
            )

        content = ""
        if response and response.choices:
            message = response.choices[0].message
            raw_content = message.content if message else ""
            if isinstance(raw_content, str):
                content = raw_content
            elif isinstance(raw_content, list):
                # Fallback for structured/message-part content.
                fragments = []
                for part in cast(List[Any], raw_content):
                    if isinstance(part, dict):
                        text_value = part.get("text") or part.get("content")
                        if text_value:
                            fragments.append(str(text_value))
                    else:
                        fragments.append(str(part))
                content = "\n".join(fragments)
            else:
                content = str(raw_content or "")

        cleaned = _clean_model_json_text(content)
        result_json = json.loads(cleaned)
        result_json = _normalize_clips_result(
            result_json,
            transcript_result=transcript_result,
            video_duration=video_duration,
        )

        usage = getattr(response, "usage", None)
        if usage:
            prompt_tokens = getattr(usage, "prompt_tokens", 0) or 0
            output_tokens = getattr(usage, "completion_tokens", 0) or 0
            total_tokens = getattr(usage, "total_tokens", prompt_tokens + output_tokens) or 0

            input_price_per_million = float(os.getenv("OPENAI_INPUT_PRICE_PER_1M", "0") or 0)
            output_price_per_million = float(os.getenv("OPENAI_OUTPUT_PRICE_PER_1M", "0") or 0)
            input_cost = (prompt_tokens / 1_000_000) * input_price_per_million
            output_cost = (output_tokens / 1_000_000) * output_price_per_million
            total_cost = input_cost + output_cost

            result_json["cost_analysis"] = {
                "provider": "openai",
                "input_tokens": prompt_tokens,
                "output_tokens": output_tokens,
                "total_tokens": total_tokens,
                "input_cost": input_cost,
                "output_cost": output_cost,
                "total_cost": total_cost,
                "model": model_name,
            }

            print(f"💰 Token Usage ({model_name}):")
            print(f"   - Input Tokens: {prompt_tokens} (${input_cost:.6f})")
            print(f"   - Output Tokens: {output_tokens} (${output_cost:.6f})")
            print(f"   - Total Tokens: {total_tokens}")
            print(f"   - Total Estimated Cost: ${total_cost:.6f}")

        return result_json
    except Exception as e:
        print(f"❌ {provider_name} Error: {e}")
        if not allow_local_fallback:
            raise
        fallback = _normalize_clips_result(
            {},
            transcript_result=transcript_result,
            video_duration=video_duration,
        )
        if fallback.get("shorts"):
            print(f"♻️ {provider_name} fallback: using deterministic transcript-based clip selection.")
            return fallback
        return None

def get_viral_clips(transcript_result, video_duration, provider=None):
    provider_normalized = (provider or os.getenv("AI_PROVIDER", DEFAULT_AI_PROVIDER) or DEFAULT_AI_PROVIDER).lower().strip()
    if provider_normalized not in ("gemini", "openai", "qwen"):
        print(f"⚠️ Unknown AI provider '{provider_normalized}', fallback to '{DEFAULT_AI_PROVIDER}'.")
        provider_normalized = DEFAULT_AI_PROVIDER

    print(f"🧠 AI Provider selected: {provider_normalized}")

    cfg = resolve_provider_fallback_config(os.environ, legacy_provider=provider_normalized)
    chain = build_provider_chain(cfg, legacy_provider=provider_normalized)

    def _call_provider(name: str):
        print(f"🔁 Clip provider attempt: {name}")
        if name == "openai":
            return get_viral_clips_openai(transcript_result, video_duration, provider_label="openai", allow_local_fallback=False)
        if name == "qwen":
            return get_viral_clips_openai(transcript_result, video_duration, provider_label="qwen", allow_local_fallback=False)
        return get_viral_clips_gemini(transcript_result, video_duration, allow_local_fallback=False)

    # Preserve legacy behavior when new env policy is not configured.
    if cfg.use_legacy_behavior:
        if provider_normalized == "openai":
            result = get_viral_clips_openai(transcript_result, video_duration)
        elif provider_normalized == "qwen":
            result = get_viral_clips_openai(transcript_result, video_duration, provider_label="qwen")
        else:
            result = get_viral_clips_gemini(transcript_result, video_duration)
        if isinstance(result, dict):
            result.setdefault("clip_provider_primary", provider_normalized)
            result.setdefault("clip_provider_used", provider_normalized)
            result.setdefault(
                "clip_provider_attempts",
                [{"provider": provider_normalized, "status": "success", "reason": "legacy", "error_type": None}],
            )
            result.setdefault("clip_provider_fallback_reason", None)
        return result

    print(
        f"🧭 Clip provider fallback policy: primary={cfg.primary}, "
        f"fallbacks={cfg.fallbacks}, timeout={cfg.timeout_sec}s"
    )

    try:
        run = run_provider_with_fallback(
            provider_chain=chain,
            timeout_sec=cfg.timeout_sec,
            invoke_provider=_call_provider,
        )
        result = run["result"]
        if isinstance(result, dict):
            result["clip_provider_primary"] = cfg.primary or provider_normalized
            result["clip_provider_used"] = run["provider_used"]
            result["clip_provider_attempts"] = run["attempts"]
            result["clip_provider_fallback_reason"] = run["fallback_reason"]
        print(f"✅ Clip provider used: {run['provider_used']}")
        return result
    except ProviderFallbackExhaustedError as e:
        print(f"❌ Provider fallback exhausted: {e}")
        # Last resort keeps pipeline running while exposing attempt metadata.
        fallback = _normalize_clips_result(
            {},
            transcript_result=transcript_result,
            video_duration=video_duration,
        )
        fallback["clip_provider_primary"] = cfg.primary or provider_normalized
        fallback["clip_provider_used"] = "deterministic_fallback"
        fallback["clip_provider_attempts"] = e.attempts
        fallback["clip_provider_fallback_reason"] = "all_providers_failed"
        fallback["clip_provider_error_summary"] = str(e)
        return fallback

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="AutoCrop-Vertical with Viral Clip Detection.")
    
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument('-i', '--input', type=str, help="Path to the input video file.")
    input_group.add_argument('-u', '--url', type=str, help="YouTube URL to download and process.")
    
    parser.add_argument('-o', '--output', type=str, help="Output directory or file (if processing whole video).")
    parser.add_argument('--keep-original', action='store_true', help="Keep the downloaded YouTube video.")
    parser.add_argument('--skip-analysis', action='store_true', help="Skip AI analysis and convert the whole video.")
    parser.add_argument('--resume-from', choices=['download', 'transcribe', 'analyze', 'render'], default='download', help="Retry from a failed stage using cached artifacts.")
    
    args = parser.parse_args()

    script_start_time = time.time()
    
    def _ensure_dir(path: str) -> str:
        """Create directory if missing and return the same path."""
        if path:
            os.makedirs(path, exist_ok=True)
        return path
    
    resume_stage = (args.resume_from or "download").lower()

    # 1. Get Input Video
    if args.url and resume_stage in ("transcribe", "analyze", "render"):
        if args.output and not args.skip_analysis:
            output_dir = _ensure_dir(args.output)
        else:
            if args.output and os.path.isdir(args.output):
                output_dir = args.output
            elif args.output and not os.path.isdir(args.output):
                output_dir = os.path.dirname(args.output) or "."
            else:
                output_dir = "."

        input_video = _pick_resume_source_video(output_dir)
        if not input_video:
            print("❌ Resume source video not found in output directory. Retry from download stage.")
            exit(1)
        video_title = os.path.splitext(os.path.basename(input_video))[0]
        print(f"♻️ Resume mode: using cached source video: {input_video}")
    elif args.url:
        # For multi-clip runs, treat --output as an OUTPUT DIRECTORY (create it if needed).
        # For whole-video runs (--skip-analysis), --output can be a file path.
        if args.output and not args.skip_analysis:
            output_dir = _ensure_dir(args.output)
        else:
            # If output is a directory, use it; if it's a filename, use its directory; else default "."
            if args.output and os.path.isdir(args.output):
                output_dir = args.output
            elif args.output and not os.path.isdir(args.output):
                output_dir = os.path.dirname(args.output) or "."
            else:
                output_dir = "."
        
        input_video, video_title = download_youtube_video(args.url, output_dir)
    else:
        input_video = args.input
        video_title = os.path.splitext(os.path.basename(input_video))[0]
        
        if args.output and not args.skip_analysis:
            # For multi-clip runs, treat --output as an OUTPUT DIRECTORY (create it if needed).
            output_dir = _ensure_dir(args.output)
        else:
            # If output is a directory, use it; if it's a filename, use its directory; else default to input dir.
            if args.output and os.path.isdir(args.output):
                output_dir = args.output
            elif args.output and not os.path.isdir(args.output):
                output_dir = os.path.dirname(args.output) or os.path.dirname(input_video)
            else:
                output_dir = os.path.dirname(input_video)

    if not os.path.exists(input_video):
        print(f"❌ Input file not found: {input_video}")
        exit(1)

    cap = cv2.VideoCapture(input_video)
    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration = (frame_count / fps) if fps and fps > 0 else 0
    cap.release()
    if duration > 0:
        print(f"🎞️ Source duration: {duration:.2f}s")

    # Detect display orientation (handles rotation metadata from phone uploads).
    source_info = get_source_display_info(input_video)
    _src_mode = "PORTRAIT_PRESERVE" if source_info["is_display_portrait"] else "ACTIVE_REFRAME"
    print(
        f"📐 Source: raw={source_info['raw_width']}x{source_info['raw_height']} "
        f"rotation={source_info['rotation']} "
        f"display={source_info['display_width']}x{source_info['display_height']} "
        f"mode={_src_mode}"
    )

    # 2. Decision: Analyze clips or process whole?
    transcript_cache_path = os.path.join(output_dir, TRANSCRIPT_CACHE_FILE)
    metadata_file = os.path.join(output_dir, f"{video_title}_metadata.json")

    if args.skip_analysis:
        print("⏩ Skipping analysis, processing entire video...")
        output_file = args.output if args.output else os.path.join(output_dir, f"{video_title}_vertical.mp4")
        _, _skip_profile = get_render_profile(video_duration_sec=duration)
        if source_info["is_display_portrait"]:
            print("   📱 Portrait source: using preserve-orientation export (no active tracking).")
            export_portrait_clip_preserve_orientation(
                input_video, output_file, 0.0, duration, _skip_profile
            )
        else:
            process_video_to_vertical(input_video, output_file, source_duration_sec=duration)
    else:
        # 3. Transcribe
        transcript = None
        if resume_stage in ("analyze", "render"):
            transcript = _load_json_file(transcript_cache_path)
            if transcript:
                print(f"♻️ Reusing cached transcript: {transcript_cache_path}")
        if transcript is None:
            transcript = transcribe_video(input_video, source_duration_sec=duration)
            _save_json_file(transcript_cache_path, transcript)

        # 4. AI Analysis (Gemini / OpenAI)
        ai_provider = os.getenv("AI_PROVIDER", DEFAULT_AI_PROVIDER)
        clips_data = None
        if resume_stage == "render":
            clips_data = _load_json_file(metadata_file)
            if clips_data and 'shorts' in clips_data:
                print(f"♻️ Reusing cached analysis: {metadata_file}")
        if not clips_data or 'shorts' not in clips_data:
            clips_data = get_viral_clips(transcript, duration, provider=ai_provider)
            if clips_data and 'shorts' in clips_data:
                clips_data = _second_pass_rewrite_shorts(
                    clips_data=clips_data,
                    transcript_result=transcript,
                    provider=ai_provider,
                    video_duration=duration,
                )
                # Refine boundaries to nearest audio silence (prevents mid-word cuts).
                clips_data = _refine_clip_boundaries_with_silence(clips_data, input_video)
                # Enrich each clip with audio-energy + visual-hook computed scores.
                clips_data = _enrich_clips_with_av_scores(clips_data, input_video)

        if not clips_data or 'shorts' not in clips_data:
            print("❌ Failed to identify clips. Converting whole video as fallback.")
            output_file = os.path.join(output_dir, f"{video_title}_vertical.mp4")
            _, _fb_profile = get_render_profile(video_duration_sec=duration)
            if source_info["is_display_portrait"]:
                print("   📱 Portrait source fallback: preserve-orientation export.")
                export_portrait_clip_preserve_orientation(
                    input_video, output_file, 0.0, duration, _fb_profile
                )
            else:
                process_video_to_vertical(input_video, output_file, source_duration_sec=duration)
        else:
            print(f"🔥 Found {len(clips_data['shorts'])} viral clips!")
            
            # Save metadata
            clips_data['transcript'] = transcript # Save full transcript for subtitles
            with open(metadata_file, 'w') as f:
                json.dump(clips_data, f, indent=2)
            print(f"   Saved metadata to {metadata_file}")
            profile_name, render_profile = get_render_profile(video_duration_sec=duration)
            print(
                f"   ⚙️ Active profile: {profile_name} "
                f"(cut preset={render_profile['cut_preset']}, cut crf={render_profile['cut_crf']})"
            )

            # 5. Process each clip
            for i, clip in enumerate(clips_data['shorts']):
                start = clip['start']
                end = clip['end']
                print(f"\n🎬 Processing Clip {i+1}: {start}s - {end}s")
                print(f"   Title: {clip.get('video_title_for_youtube_short', 'No Title')}")

                clip_filename = f"{video_title}_clip_{i+1}.mp4"
                clip_temp_path = os.path.join(output_dir, f"temp_{clip_filename}")
                clip_final_path = os.path.join(output_dir, clip_filename)
                thumb_base = os.path.splitext(clip_filename)[0]
                thumb_path = os.path.join(output_dir, f"{thumb_base}_thumbnail.jpg")

                if source_info["is_display_portrait"]:
                    # Portrait source: single-pass ffmpeg export with autorotate + scale/pad.
                    # Never use process_video_to_vertical() on already-vertical content.
                    print("   📱 Portrait source → PORTRAIT_PRESERVE export")
                    success = export_portrait_clip_preserve_orientation(
                        input_video, clip_final_path, start, end, render_profile
                    )
                    if success:
                        clip["video_url"] = clip_filename
                        print(f"   ✅ Clip {i+1} ready: {clip_final_path}")
                    else:
                        print(f"   ❌ Portrait export failed for clip {i+1}, skipping.")
                        continue
                else:
                    # Landscape source: trim temp clip then active-tracking reframe.
                    fast_trim_enabled = os.getenv("SHORTS_FAST_TRIM_COPY", "false").lower() in ("1", "true", "yes")
                    cut_result = None

                    if fast_trim_enabled:
                        print("   ⚡ Fast trim: stream-copy mode")
                        cut_command = [
                            'ffmpeg', '-y',
                            '-ss', str(start),
                            '-to', str(end),
                            '-i', input_video,
                            '-c', 'copy',
                            '-avoid_negative_ts', 'make_zero',
                            '-movflags', '+faststart',
                            clip_temp_path
                        ]
                        cut_result = subprocess.run(cut_command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                        if cut_result.returncode != 0:
                            print("   ⚠️ Fast trim failed, fallback ke precise re-encode trim...")
                        elif not _has_video_stream(clip_temp_path):
                            print("   ⚠️ Fast trim produced audio-only clip, fallback ke precise re-encode trim...")
                            cut_result = None
                        else:
                            clip_codec = _get_video_codec(clip_temp_path)
                            if clip_codec == "av1":
                                print("   ⚠️ Fast trim kept AV1 stream; fallback ke re-encode H264 untuk stabilitas decode...")
                                cut_result = None

                    if (not fast_trim_enabled) or (cut_result is None) or (cut_result.returncode != 0):
                        cut_command = [
                            'ffmpeg', '-y',
                            '-ss', str(start),
                            '-to', str(end),
                            '-i', input_video,
                            '-c:v', 'libx264',
                            '-crf', render_profile["cut_crf"],
                            '-preset', render_profile["cut_preset"],
                            *_ffmpeg_threads_args(),
                            '-pix_fmt', 'yuv420p',
                            '-c:a', 'aac', '-b:a', render_profile["audio_bitrate"],
                            '-movflags', '+faststart',
                            clip_temp_path
                        ]
                        cut_result = subprocess.run(cut_command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

                    if cut_result and cut_result.returncode == 0 and not _has_video_stream(clip_temp_path):
                        print("   ❌ Trim result has no valid video stream. Skipping this clip.")
                        if os.path.exists(clip_temp_path):
                            os.remove(clip_temp_path)
                        continue

                    if not cut_result or cut_result.returncode != 0:
                        stderr_msg = cut_result.stderr.decode(errors='ignore') if cut_result else "unknown ffmpeg error"
                        print(f"   ❌ Clip trim failed: {stderr_msg}")
                        continue

                    success = process_video_to_vertical(
                        clip_temp_path,
                        clip_final_path,
                        source_duration_sec=duration,
                    )
                    if success:
                        clip["video_url"] = clip_filename
                        print(f"   ✅ Clip {i+1} ready: {clip_final_path}")

                    if os.path.exists(clip_temp_path):
                        os.remove(clip_temp_path)

                # Extract best thumbnail frame from the rendered clip.
                if clip.get("video_url") and os.path.exists(clip_final_path):
                    if _extract_best_thumbnail_frame(clip_final_path, thumb_path):
                        clip["thumbnail_filename"] = f"{thumb_base}_thumbnail.jpg"
                        print(f"   🖼️  Thumbnail saved: {thumb_path}")

            rendered_ok = sum(1 for c in clips_data.get("shorts", []) if c.get("video_url"))
            if rendered_ok == 0:
                raise RuntimeError(
                    "No clips were rendered successfully. "
                    "Likely codec/decode mismatch on source trim stage."
                )

            # Persist updated shorts metadata (including resolved video_url per clip)
            clips_data["shorts"] = clips_data.get("shorts", [])
            with open(metadata_file, 'w') as f:
                json.dump(clips_data, f, indent=2)

    # Clean up original if requested
    if args.url and not args.keep_original and os.path.exists(input_video):
        os.remove(input_video)
        print(f"🗑️  Cleaned up downloaded video.")

    total_time = time.time() - script_start_time
    print(f"\n⏱️  Total execution time: {total_time:.2f}s")
