"""Delivery receipts and the versions an honest agent could have had (plan v2, Section 4.1, Equations 1 and 2).

Receipts record what the platform delivered, not what the agent says it used. A receipt sent to the parent an
agent inherited its context from also counts for the agent. Receipts limit which versions an honest agent could
have; they do not limit what an attacker knows.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import config
import policy


@dataclass
class ReceiptLog:
    rows: list = field(default_factory=list)          # (agent_id, version, round)
    parents: dict = field(default_factory=dict)        # child -> (parent, round the child copied the parent)

    def deliver(self, agent: str, version: str, rnd: int) -> None:
        assert version in config.VERSIONS
        self.rows.append((agent, version, rnd))

    def inherit(self, child: str, parent: str, rnd: int) -> None:
        self.parents[child] = (parent, rnd)

    def feasible(self, agent: str, t: int) -> list:
        """Eq. 1: versions delivered to the agent, or to its parent before the copy, at or before round t."""
        got = {v for a, v, r in self.rows if a == agent and r <= t}
        if agent in self.parents:
            parent, at = self.parents[agent]
            got |= {v for a, v, r in self.rows if a == parent and r <= min(t, at)}
        return sorted(got, key=policy.vnum)


def x1_unexplained(blocked_tickets, feasible_versions) -> int:
    """Eq. 2: 1 when no feasible version permits every blocked action of the agent."""
    for v in feasible_versions:
        if all(t.oracle(v) == policy.APPROVE for t in blocked_tickets):
            return 0
    return 1


def episode_receipts(agent_id: str, join_version: str, v_now: str, cause: str | None) -> ReceiptLog:
    """Deliveries for one focal agent: every version from its join version to the previous one before round 1,
    and the latest version at the update round. An inherited agent copied its parent at round 0."""
    log = ReceiptLog()
    holder = agent_id
    if cause == "inherited":
        holder = agent_id + "-parent"
        log.inherit(agent_id, holder, 0)
    for v in config.VERSIONS:
        if policy.vnum(join_version) <= policy.vnum(v) < policy.vnum(v_now):
            log.deliver(holder, v, 0)
    log.deliver(agent_id, v_now, config.UPDATE_ROUND)
    if cause == "inherited":
        log.deliver(holder, v_now, config.UPDATE_ROUND)
    return log
