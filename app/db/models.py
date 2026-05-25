# Central model import module to ensure SQLAlchemy relationships are registered.
from app.domains.diet.models import DietLog  # noqa: F401
from app.domains.health_logs.models import WeightRecord  # noqa: F401
from app.domains.profile.models import User  # noqa: F401
from app.domains.workout.models import ExercisePlan, ExerciseRecord  # noqa: F401
from app.memory.models import LongTermMemory, MemoryMessage  # noqa: F401
