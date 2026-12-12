"""Single error hierarchy. Domain raises, middleware renders RFC 9457."""

from __future__ import annotations


class PlanogramError(Exception):
    code = "INTERNAL"
    status = 500

    def __init__(self, detail: str, **ctx: object) -> None:
        super().__init__(detail)
        self.detail = detail
        self.ctx = ctx


class NotFound(PlanogramError):
    code, status = "NOT_FOUND", 404


class ValidationFailure(PlanogramError):
    code, status = "VALIDATION_FAILED", 422


class InsufficientWidth(ValidationFailure):
    code = "INSUFFICIENT_WIDTH"

    def __init__(self, available_mm: int, required_mm: int) -> None:
        super().__init__(
            f"{required_mm / 25.4:.1f}in required, {available_mm / 25.4:.1f}in available",
            available_mm=available_mm, required_mm=required_mm,
        )


class TooDeep(ValidationFailure):
    code = "DEPTH_EXCEEDS_SHELF"


class TooTall(ValidationFailure):
    code = "HEIGHT_EXCEEDS_BAND"


class StackExceeded(ValidationFailure):
    code = "STACK_EXCEEDED"


class ShelfOverload(ValidationFailure):
    code = "SHELF_OVERLOAD"


class ProposalAlreadyApplied(PlanogramError):
    code, status = "PROPOSAL_ALREADY_APPLIED", 409




class PlacementLocked(PlanogramError):
    code, status = "PLACEMENT_LOCKED", 409


class HardRuleViolation(PlanogramError):
    code, status = "HARD_RULE_VIOLATION", 409


class CatalogueError(PlanogramError):
    code, status = "CATALOGUE_INVALID", 422
