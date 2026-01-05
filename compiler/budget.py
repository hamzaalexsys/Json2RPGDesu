"""
LLM Cost Tracking and Budget Management.

Provides budget controls to prevent runaway API costs during compilation.
Tracks token usage per agent and calculates real-time cost estimates.
"""

from dataclasses import dataclass, field
from typing import Dict, Optional, List
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class BudgetExceededError(Exception):
    """Raised when compilation would exceed the configured budget."""
    
    def __init__(self, message: str, current_cost: float, budget_limit: float):
        super().__init__(message)
        self.current_cost = current_cost
        self.budget_limit = budget_limit


class BudgetWarning(Exception):
    """Warning raised when approaching budget limit."""
    pass


@dataclass
class BudgetConfig:
    """Configuration for LLM budget limits."""
    
    # Token limits
    max_tokens_per_compilation: int = 500_000
    
    # Cost limits
    max_cost_usd: float = 50.0
    
    # DeepSeek V3 pricing (per 1K tokens)
    # These are cache-miss prices; cache hits are cheaper
    token_cost_per_1k_input: float = 0.00014   # $0.14 per 1M input tokens
    token_cost_per_1k_output: float = 0.00028  # $0.28 per 1M output tokens
    
    # Warning threshold
    warn_at_percent: int = 80
    
    # Whether to enforce limits (if False, only warns)
    enforce_limits: bool = True
    
    # Whether to log detailed cost breakdowns
    verbose_logging: bool = True


@dataclass
class AgentUsage:
    """Track usage for a single agent."""
    input_tokens: int = 0
    output_tokens: int = 0
    call_count: int = 0
    
    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens
    
    def cost(self, config: BudgetConfig) -> float:
        """Calculate cost for this agent's usage."""
        input_cost = (self.input_tokens / 1000) * config.token_cost_per_1k_input
        output_cost = (self.output_tokens / 1000) * config.token_cost_per_1k_output
        return input_cost + output_cost


@dataclass
class CompilerBudget:
    """
    Tracks LLM token usage and costs during compilation.
    
    Usage:
        budget = CompilerBudget(BudgetConfig())
        
        # Before making an LLM call
        budget.check_budget(estimated_tokens=5000)
        
        # After receiving response
        budget.track_usage("entity_extractor", input_tokens=1000, output_tokens=2000)
        
        # At end of compilation
        print(budget.get_summary())
    """
    
    config: BudgetConfig = field(default_factory=BudgetConfig)
    
    # Per-agent tracking
    agent_usage: Dict[str, AgentUsage] = field(default_factory=dict)
    
    # Timestamps
    started_at: Optional[datetime] = None
    
    # Warning state
    _warning_issued: bool = field(default=False, repr=False)
    
    def __post_init__(self):
        self.started_at = datetime.now()
    
    @property
    def total_input_tokens(self) -> int:
        """Total input tokens across all agents."""
        return sum(u.input_tokens for u in self.agent_usage.values())
    
    @property
    def total_output_tokens(self) -> int:
        """Total output tokens across all agents."""
        return sum(u.output_tokens for u in self.agent_usage.values())
    
    @property
    def total_tokens(self) -> int:
        """Total tokens (input + output) across all agents."""
        return self.total_input_tokens + self.total_output_tokens
    
    @property
    def total_cost(self) -> float:
        """Total cost in USD."""
        return sum(u.cost(self.config) for u in self.agent_usage.values())
    
    @property
    def budget_percent_used(self) -> float:
        """Percentage of budget consumed (based on cost)."""
        if self.config.max_cost_usd <= 0:
            return 0.0
        return (self.total_cost / self.config.max_cost_usd) * 100
    
    @property
    def token_percent_used(self) -> float:
        """Percentage of token budget consumed."""
        if self.config.max_tokens_per_compilation <= 0:
            return 0.0
        return (self.total_tokens / self.config.max_tokens_per_compilation) * 100
    
    def track_usage(
        self, 
        agent_name: str, 
        input_tokens: int, 
        output_tokens: int
    ) -> None:
        """
        Track token usage for an agent.
        
        Args:
            agent_name: Name of the agent (e.g., "entity_extractor")
            input_tokens: Number of input/prompt tokens used
            output_tokens: Number of output/completion tokens generated
        """
        if agent_name not in self.agent_usage:
            self.agent_usage[agent_name] = AgentUsage()
        
        usage = self.agent_usage[agent_name]
        usage.input_tokens += input_tokens
        usage.output_tokens += output_tokens
        usage.call_count += 1
        
        if self.config.verbose_logging:
            cost = (input_tokens / 1000) * self.config.token_cost_per_1k_input + \
                   (output_tokens / 1000) * self.config.token_cost_per_1k_output
            logger.debug(
                f"[Budget] {agent_name}: +{input_tokens} in, +{output_tokens} out "
                f"(${cost:.4f}) | Total: ${self.total_cost:.4f}"
            )
        
        # Check if we should issue a warning
        self._check_warning()
    
    def check_budget(self, estimated_tokens: int) -> bool:
        """
        Check if an operation would exceed budget.
        
        Args:
            estimated_tokens: Estimated tokens for the upcoming operation
            
        Returns:
            True if within budget
            
        Raises:
            BudgetExceededError: If operation would exceed budget and enforce_limits is True
        """
        # Check token limit
        projected_tokens = self.total_tokens + estimated_tokens
        if projected_tokens > self.config.max_tokens_per_compilation:
            message = (
                f"Operation would exceed token limit: "
                f"{projected_tokens:,} > {self.config.max_tokens_per_compilation:,}"
            )
            if self.config.enforce_limits:
                raise BudgetExceededError(
                    message, 
                    self.total_cost, 
                    self.config.max_cost_usd
                )
            else:
                logger.warning(f"[Budget Warning] {message}")
        
        # Estimate cost for projected tokens (rough estimate using average)
        avg_cost_per_token = (
            self.config.token_cost_per_1k_input + 
            self.config.token_cost_per_1k_output
        ) / 2000  # Average of input/output per token
        
        projected_cost = self.total_cost + (estimated_tokens * avg_cost_per_token)
        
        if projected_cost > self.config.max_cost_usd:
            message = (
                f"Operation would exceed cost limit: "
                f"${projected_cost:.2f} > ${self.config.max_cost_usd:.2f}"
            )
            if self.config.enforce_limits:
                raise BudgetExceededError(
                    message,
                    self.total_cost,
                    self.config.max_cost_usd
                )
            else:
                logger.warning(f"[Budget Warning] {message}")
        
        return True
    
    def _check_warning(self) -> None:
        """Issue warning if approaching budget limit."""
        if self._warning_issued:
            return
        
        percent = max(self.budget_percent_used, self.token_percent_used)
        
        if percent >= self.config.warn_at_percent:
            self._warning_issued = True
            logger.warning(
                f"[Budget Warning] {percent:.1f}% of budget consumed! "
                f"Tokens: {self.total_tokens:,}/{self.config.max_tokens_per_compilation:,}, "
                f"Cost: ${self.total_cost:.2f}/${self.config.max_cost_usd:.2f}"
            )
    
    def get_cost_breakdown(self) -> Dict[str, Dict[str, float]]:
        """
        Get detailed cost breakdown by agent.
        
        Returns:
            Dictionary with per-agent costs and totals
        """
        breakdown = {}
        
        for agent_name, usage in self.agent_usage.items():
            breakdown[agent_name] = {
                "input_tokens": usage.input_tokens,
                "output_tokens": usage.output_tokens,
                "total_tokens": usage.total_tokens,
                "call_count": usage.call_count,
                "cost_usd": usage.cost(self.config)
            }
        
        breakdown["_total"] = {
            "input_tokens": self.total_input_tokens,
            "output_tokens": self.total_output_tokens,
            "total_tokens": self.total_tokens,
            "call_count": sum(u.call_count for u in self.agent_usage.values()),
            "cost_usd": self.total_cost
        }
        
        return breakdown
    
    def get_summary(self) -> str:
        """
        Get a formatted summary of budget usage.
        
        Returns:
            Multi-line string with budget summary
        """
        lines = [
            "",
            "=" * 60,
            "LLM BUDGET SUMMARY",
            "=" * 60,
            f"Total Tokens: {self.total_tokens:,} / {self.config.max_tokens_per_compilation:,} "
            f"({self.token_percent_used:.1f}%)",
            f"  - Input:  {self.total_input_tokens:,}",
            f"  - Output: {self.total_output_tokens:,}",
            f"",
            f"Total Cost: ${self.total_cost:.4f} / ${self.config.max_cost_usd:.2f} "
            f"({self.budget_percent_used:.1f}%)",
            f"",
            "Per-Agent Breakdown:",
        ]
        
        # Sort agents by cost (descending)
        sorted_agents = sorted(
            self.agent_usage.items(),
            key=lambda x: x[1].cost(self.config),
            reverse=True
        )
        
        for agent_name, usage in sorted_agents:
            cost = usage.cost(self.config)
            lines.append(
                f"  {agent_name}: {usage.total_tokens:,} tokens, "
                f"{usage.call_count} calls, ${cost:.4f}"
            )
        
        if self.started_at:
            duration = (datetime.now() - self.started_at).total_seconds()
            lines.append(f"")
            lines.append(f"Duration: {duration:.1f}s")
            if duration > 0:
                tokens_per_second = self.total_tokens / duration
                lines.append(f"Throughput: {tokens_per_second:.0f} tokens/sec")
        
        lines.append("=" * 60)
        
        return "\n".join(lines)
    
    def to_dict(self) -> Dict:
        """Serialize budget data for checkpointing."""
        return {
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_cost": self.total_cost,
            "agent_usage": {
                name: {
                    "input_tokens": u.input_tokens,
                    "output_tokens": u.output_tokens,
                    "call_count": u.call_count
                }
                for name, u in self.agent_usage.items()
            },
            "started_at": self.started_at.isoformat() if self.started_at else None
        }
    
    @classmethod
    def from_dict(cls, data: Dict, config: Optional[BudgetConfig] = None) -> 'CompilerBudget':
        """Restore budget from checkpoint data."""
        budget = cls(config=config or BudgetConfig())
        
        for agent_name, usage_data in data.get("agent_usage", {}).items():
            budget.agent_usage[agent_name] = AgentUsage(
                input_tokens=usage_data.get("input_tokens", 0),
                output_tokens=usage_data.get("output_tokens", 0),
                call_count=usage_data.get("call_count", 0)
            )
        
        if data.get("started_at"):
            budget.started_at = datetime.fromisoformat(data["started_at"])
        
        return budget
