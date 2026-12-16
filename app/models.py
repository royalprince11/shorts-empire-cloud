"""
Pydantic Schemas for Request/Response validation.
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class ChannelCreate(BaseModel):
    name: str = Field(..., description="Display name for the channel")
    niche: str = Field(..., description="Primary content niche")
    sub_niches: Optional[List[str]] = Field(default_factory=list, description="Sub-niches / content angles")
    target_audience: Optional[str] = Field("General demographic", description="Target viewer persona")
    tone_and_style: Optional[str] = Field("Punchy, dynamic, high-retention", description="Aesthetic and voiceover guidelines")
    posting_schedule: Optional[List[str]] = Field(default=["12:00", "18:30", "21:00"], description="Peak posting times")
    ai_auto_niche_enabled: bool = Field(True, description="Enable AI autonomous niche angle discovery")
    category: Optional[str] = None
    subcategory: Optional[str] = None
    default_language: Optional[str] = "Hinglish"
    visual_style: Optional[str] = "paper_documentary"
    default_hashtags: Optional[str] = ""
    social_handle: Optional[str] = ""

class ChannelUpdate(BaseModel):
    name: Optional[str] = None
    niche: Optional[str] = None
    sub_niches: Optional[List[str]] = None
    target_audience: Optional[str] = None
    tone_and_style: Optional[str] = None
    posting_schedule: Optional[List[str]] = None
    ai_auto_niche_enabled: Optional[bool] = None
    youtube_status: Optional[str] = None
    instagram_status: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    default_language: Optional[str] = None
    visual_style: Optional[str] = None
    default_hashtags: Optional[str] = None
    social_handle: Optional[str] = None

class ChannelResponse(BaseModel):
    channel_id: str
    name: str
    niche: str
    sub_niches: List[str]
    ai_auto_niche_enabled: bool
    target_audience: str
    tone_and_style: str
    posting_schedule: List[str]
    youtube_status: str
    youtube_channel_name: str
    youtube_quota_used: int
    instagram_status: str
    instagram_account_name: str
    category: str = "india_affairs"
    subcategory: str = "all"
    default_language: str = "Hinglish"
    visual_style: str = "paper_documentary"
    default_hashtags: str = ""
    social_handle: str = ""
    autopilot_enabled: bool = False
    videos_per_day: int = 1
    publish_times_ist: List[str] = ["18:00"]
    production_mode: str = "smart_hybrid"
    oauth_connected: bool = False
    created_at: str
    updated_at: str

class PipelineTaskCreate(BaseModel):
    channel_id: str
    topic: Optional[str] = None
    hook: Optional[str] = None
    render_engine: Optional[str] = "local"

class PipelineTaskResponse(BaseModel):
    task_id: str
    channel_id: str
    topic: str
    hook: str
    script_text: str
    visual_prompts: List[str]
    duration_sec: int
    stage: str
    render_engine: str
    video_path: str
    thumbnail_path: str
    scheduled_time: str
    published_time: str
    retry_count: int
    last_error: str
    created_at: str
    updated_at: str
    audit: Optional[Dict[str, Any]] = None

class QualityAuditResponse(BaseModel):
    audit_id: str
    task_id: str
    hook_score: float
    caption_sync_score: float
    visual_pacing_score: float
    license_score: float
    overall_score: float
    verdict: str
    details: Dict[str, Any]
    created_at: str

class SupervisorStatusResponse(BaseModel):
    is_active: bool
    kill_switch_active: bool
    sandbox_mode: bool
    last_action: str
    next_scheduled_action: str
    total_tasks: int
    tasks_by_stage: Dict[str, int]
    recent_logs: List[Dict[str, Any]]

class ToggleStateRequest(BaseModel):
    enabled: bool

class OAuthConnectRequest(BaseModel):
    platform: str  # "youtube" or "instagram"
    channel_id: str
    client_id: Optional[str] = ""
    client_secret: Optional[str] = ""
    access_token: Optional[str] = ""
    account_name: Optional[str] = ""
    sandbox_simulate: bool = False

class StorageFolderMetric(BaseModel):
    name: str
    path: str
    file_count: int
    size_mb: float
    status: str

class StorageOverview(BaseModel):
    folders: List[StorageFolderMetric]
    total_size_mb: float
    warning_threshold_mb: float
    is_warning: bool
