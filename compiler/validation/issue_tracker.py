"""
Issue tracker for managing validation issues.
"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)


class IssueSeverity(Enum):
    """Severity levels for issues."""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class IssueType(Enum):
    """Types of validation issues."""
    DANGLING_REF = "dangling_ref"
    UNREACHABLE = "unreachable"
    DEAD_END = "dead_end"
    NO_CHOICES = "no_choices"
    MISSING_COMBAT_PATH = "missing_combat_path"
    ORPHAN_VOTING_OPTION = "orphan_voting_option"
    INVALID_EFFECT = "invalid_effect"
    CYCLE_ONLY = "cycle_only"
    MISSING_START = "missing_start"


@dataclass
class Issue:
    """A validation issue."""
    id: str
    type: IssueType
    severity: IssueSeverity
    scene_id: str
    message: str
    details: Dict[str, Any] = field(default_factory=dict)
    auto_fixable: bool = True
    fixed: bool = False
    fix_result: Optional[Dict[str, Any]] = None
    detected_at: datetime = field(default_factory=datetime.utcnow)
    fixed_at: Optional[datetime] = None
    
    def mark_fixed(self, fix_result: Dict[str, Any]) -> None:
        """Mark the issue as fixed."""
        self.fixed = True
        self.fix_result = fix_result
        self.fixed_at = datetime.utcnow()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "type": self.type.value,
            "severity": self.severity.value,
            "scene_id": self.scene_id,
            "message": self.message,
            "details": self.details,
            "auto_fixable": self.auto_fixable,
            "fixed": self.fixed
        }


class IssueTracker:
    """
    Tracks and manages validation issues.
    
    Features:
    - Issue creation and tracking
    - Severity-based filtering
    - Fix tracking
    - Statistics
    
    Example:
        tracker = IssueTracker()
        
        tracker.add_issue(
            IssueType.DANGLING_REF,
            IssueSeverity.ERROR,
            "forest_path",
            "References non-existent scene 'hidden_cave'"
        )
        
        errors = tracker.get_errors()
        print(f"Found {len(errors)} errors")
    """
    
    def __init__(self):
        """Initialize the issue tracker."""
        self._issues: List[Issue] = []
    
    def add_issue(
        self,
        issue_type: IssueType,
        severity: IssueSeverity,
        scene_id: str,
        message: str,
        details: Optional[Dict[str, Any]] = None,
        auto_fixable: bool = True
    ) -> Issue:
        """
        Add a new issue.
        
        Args:
            issue_type: Type of issue
            severity: Severity level
            scene_id: Affected scene
            message: Human-readable message
            details: Additional details
            auto_fixable: Whether issue can be auto-fixed
            
        Returns:
            Created Issue
        """
        issue = Issue(
            id=str(uuid.uuid4())[:12],
            type=issue_type,
            severity=severity,
            scene_id=scene_id,
            message=message,
            details=details or {},
            auto_fixable=auto_fixable
        )
        
        self._issues.append(issue)
        logger.debug(f"Added issue: {issue.type.value} - {scene_id}: {message}")
        
        return issue
    
    def get_all(self) -> List[Issue]:
        """Get all issues."""
        return self._issues.copy()
    
    def get_unfixed(self) -> List[Issue]:
        """Get all unfixed issues."""
        return [i for i in self._issues if not i.fixed]
    
    def get_errors(self) -> List[Issue]:
        """Get all error-level issues."""
        return [i for i in self._issues if i.severity == IssueSeverity.ERROR]
    
    def get_warnings(self) -> List[Issue]:
        """Get all warning-level issues."""
        return [i for i in self._issues if i.severity == IssueSeverity.WARNING]
    
    def get_by_type(self, issue_type: IssueType) -> List[Issue]:
        """Get issues of a specific type."""
        return [i for i in self._issues if i.type == issue_type]
    
    def get_by_scene(self, scene_id: str) -> List[Issue]:
        """Get issues for a specific scene."""
        return [i for i in self._issues if i.scene_id == scene_id]
    
    def get_auto_fixable(self) -> List[Issue]:
        """Get issues that can be auto-fixed."""
        return [i for i in self._issues if i.auto_fixable and not i.fixed]
    
    def mark_fixed(self, issue_id: str, fix_result: Dict[str, Any]) -> bool:
        """
        Mark an issue as fixed.
        
        Args:
            issue_id: Issue ID
            fix_result: Details of the fix
            
        Returns:
            True if issue was found and marked
        """
        for issue in self._issues:
            if issue.id == issue_id:
                issue.mark_fixed(fix_result)
                return True
        return False
    
    def clear(self) -> None:
        """Clear all issues."""
        self._issues = []
    
    def has_errors(self) -> bool:
        """Check if there are any unfixed errors."""
        return any(
            i.severity == IssueSeverity.ERROR and not i.fixed
            for i in self._issues
        )
    
    def get_stats(self) -> Dict[str, Any]:
        """Get issue statistics."""
        total = len(self._issues)
        fixed = sum(1 for i in self._issues if i.fixed)
        
        by_type = {}
        for issue_type in IssueType:
            by_type[issue_type.value] = sum(
                1 for i in self._issues if i.type == issue_type
            )
        
        by_severity = {}
        for severity in IssueSeverity:
            by_severity[severity.value] = sum(
                1 for i in self._issues if i.severity == severity
            )
        
        return {
            "total": total,
            "fixed": fixed,
            "unfixed": total - fixed,
            "by_type": by_type,
            "by_severity": by_severity,
            "auto_fixable": sum(1 for i in self._issues if i.auto_fixable),
            "error_count": by_severity.get("error", 0),
            "warning_count": by_severity.get("warning", 0)
        }
    
    def to_dict(self) -> List[Dict[str, Any]]:
        """Convert all issues to dictionary format."""
        return [i.to_dict() for i in self._issues]
    
    def generate_report(self) -> str:
        """Generate a human-readable report."""
        stats = self.get_stats()
        
        lines = [
            "=== Validation Report ===",
            f"Total Issues: {stats['total']}",
            f"  Errors: {stats['by_severity'].get('error', 0)}",
            f"  Warnings: {stats['by_severity'].get('warning', 0)}",
            f"  Info: {stats['by_severity'].get('info', 0)}",
            f"Fixed: {stats['fixed']} / {stats['total']}",
            "",
            "Issues by Type:"
        ]
        
        for issue_type, count in stats["by_type"].items():
            if count > 0:
                lines.append(f"  {issue_type}: {count}")
        
        lines.append("")
        lines.append("Unfixed Errors:")
        
        for issue in self.get_errors():
            if not issue.fixed:
                lines.append(f"  [{issue.scene_id}] {issue.message}")
        
        return "\n".join(lines)

