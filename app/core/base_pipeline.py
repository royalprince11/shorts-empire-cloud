"""
Base Pipeline Interface.
Provides modular contract for short-form, long-form, and podcast clipping pipelines.
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, List
from pathlib import Path

class BasePipeline(ABC):
    """Abstract Base Class for all video production pipelines."""

    def __init__(self, format_type: str, resolution: tuple[int, int], min_duration: int, max_duration: int):
        self.format_type = format_type
        self.width, self.height = resolution
        self.min_duration = min_duration
        self.max_duration = max_duration

    @abstractmethod
    def generate_topic(self, channel_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generates viral, niche-optimized topic and hook concept."""
        pass

    @abstractmethod
    def build_script(self, topic_data: Dict[str, Any], channel_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generates structured high-retention script with timeline segments."""
        pass

    @abstractmethod
    def compose_visuals(self, script_data: Dict[str, Any], channel_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Composes visual scene descriptions, background graphics, and subtitle cards."""
        pass

    @abstractmethod
    def render_video(self, task_data: Dict[str, Any], output_path: Path) -> Dict[str, Any]:
        """Renders the video package (local static_ffmpeg or Kaggle batch payload)."""
        pass

    @abstractmethod
    def run_qa_gate(self, task_data: Dict[str, Any], video_path: Path) -> Dict[str, Any]:
        """Performs rigorous automated Quality Gate verification."""
        pass
