# Platform-first goal for the Sensus IHU workspace

The workspace goal was framed as a concrete feature: a custom full-screen Apple
CarPlay update, installable by USB. Decision: reframe the primary goal as the
development platform — tooling, environment, and knowledge base — that makes
modding the IHU easier, with full-screen CarPlay/Android Auto as an example
project demonstrating what the platform can produce. The workspace is living:
the platform grows continuously and has no final "done" state; capability
milestones and the example project give the work checkable direction.

## Considered options

- Feature-first: keep the full-screen CarPlay update as the north star and the
  platform work as a means to it. Rejected: the tooling and knowledge base are
  the durable assets, and the feature is one application of them; gating all
  work on one feature hides capability already built.
- Living platform with no milestones or example: rejected — without them the
  work has no checkable direction.

## Consequences

`docs/PLAN.md` is restructured around platform pillars, with the example
project subordinate and holding concrete acceptance criteria. Goal lines in the
workspace README/AGENTS files and the docs index are updated to match.
