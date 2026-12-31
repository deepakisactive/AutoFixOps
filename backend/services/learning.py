import logging
from sqlalchemy import select
from backend.database.session import async_session_factory
from backend.models.learning_pattern import LearningPattern

logger = logging.getLogger(__name__)


class LearningService:
    async def find_match(self, signature: str) -> LearningPattern | None:
        try:
            async with async_session_factory() as session:
                result = await session.execute(
                    select(LearningPattern).where(LearningPattern.failure_signature == signature)
                )
                return result.scalar_one_or_none()
        except Exception as e:
            logger.warning(f"Error querying learning patterns: {e}")
            return None

    async def save_pattern(
        self,
        pattern_signature: str,
        root_cause: str,
        resolution: str,
        success_rate: float = 100.0,
    ) -> LearningPattern | None:
        """Persist a new learned resolution pattern or increment occurrences on match."""
        sig = (pattern_signature or "ci_failure_resolved").strip()[:160]
        rc = (root_cause or "Resolved CI incident").strip()
        res_text = (resolution or "[]").strip()
        try:
            async with async_session_factory() as session:
                result = await session.execute(
                    select(LearningPattern).where(LearningPattern.failure_signature == sig)
                )
                existing = result.scalar_one_or_none()
                if existing:
                    existing.occurrences = (existing.occurrences or 1) + 1
                    existing.root_cause = rc
                    existing.resolution = res_text
                    existing.success_rate = success_rate
                    session.add(existing)
                    await session.commit()
                    await session.refresh(existing)
                    logger.info("Updated learning pattern '%s' (occurrences=%d)", sig, existing.occurrences)
                    return existing

                pattern = LearningPattern(
                    failure_signature=sig,
                    root_cause=rc,
                    resolution=res_text,
                    success_rate=success_rate,
                    occurrences=1,
                )
                session.add(pattern)
                await session.commit()
                await session.refresh(pattern)
                logger.info("Saved new learning pattern '%s'", sig)
                return pattern
        except Exception as e:
            logger.warning(f"Error saving learning pattern '{sig}': {e}")
            return None


learning_service = LearningService()
