# 모든 모델을 여기서 임포트해 SQLAlchemy 관계(relationship)가 올바르게 해석되도록 한다.
# 어느 라우터에서 models.video_source만 임포트해도 AnalysisJob 등이 이미 등록된 상태가 된다.
from app.models.video_source import VideoSource  # noqa: F401
from app.models.analysis_job import AnalysisJob  # noqa: F401
from app.models.event import Event  # noqa: F401
from app.models.resource_metric import ResourceMetric  # noqa: F401
from app.models.roi_config import ROIConfig  # noqa: F401
from app.models.detection_feedback import DetectionFeedback  # noqa: F401
from app.models.roi_proposal import ROIProposal  # noqa: F401
