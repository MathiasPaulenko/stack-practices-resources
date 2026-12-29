# External evidence notes

This file maps the external migration stories cited in the guide to the
specific claims they support. These are not benchmark reruns in this
repository; they are primary-source readings used to keep the decision
framework honest.

## CarGurus — decomposition is an ownership problem before it is a routing problem

Source: Frank Fodera,
[Decomposition Journey at CarGurus: From Monolith to Microservices](https://cargurus.dev/2023/02/27/decomposition-journey-at-cargurus-from-monolith-to-microservices/)
(2023-02-27).

Claims supported:

- Their stated pain was operational and organizational: longer build/deploy
  times, broken workflows, bugs and unclear ownership.
- They built an internal ownership catalog, Showroom, because stale wiki
  ownership did not scale; pipeline governance (RoadTests) enforced service
  registration.
- Their first vertical-slice approach produced independently deployable
  applications but little build-time, deploy-time or isolation benefit. The
  article attributes this to unresolved coupling across five layers:
  frontend, cache synchronization, runtime dependencies, compile-time
  dependencies and data.
- They moved toward a consistent backend service pattern after learning
  that detangling full-stack slices one at a time was not fast enough.

Use in the guide: evidence that deployment independence alone is not
architectural independence, and that ownership/cataloging must precede or
accompany extraction.

## SoundCloud 2014 — seams let behavior change before code moves

Source: Phil Calçado,
[Building Products at SoundCloud—Part II: Breaking the Monolith](https://developers.soundcloud.com/blog/building-products-at-soundcloud-part-2-breaking-the-monolith/)
(2014-06-12).

Claims supported:

- SoundCloud chose bounded contexts as extraction units; user-to-user
  messages were cohesive and mostly needed references to users.
- They first refactored controller behavior behind a seam
  (`conversations_service.conversations_for`) before replacing the
  implementation with a service call.
- The transition intentionally avoided big-bang rewrites. The new service
  temporarily read the monolith database even though that was not the
  desired long-term integration model.
- Because events had to be emitted by the single system where state
  changed, they implemented read-path endpoints before the write path.
- In the extreme messaging case, cron jobs synchronized the old and new
  database models during the transition.

Use in the guide: evidence that extraction order follows write ownership
and event ownership, not just static coupling counts.

## SoundCloud 2022 — an unfinished strangler becomes its own legacy system

Source: Dónal O'Brien and Jorge Creixell,
[The End of the Public API Strangler](https://developers.soundcloud.com/blog/end-of-the-strangler/)
(2022-03-14).

Claims supported:

- The public API migration took eight years from the original Strangler
  decision to completion.
- After roughly six years of limited progress, the Strangler and monolith
  were largely unmaintained; duplicated internal/public code paths,
  knowledge loss, security exposure and scope creep followed.
- Completion began only after the team reduced scope: migrating official
  apps away from direct public API calls and consolidating common BFF
  functionality.
- They used telemetry to inventory routes, explicitly declared routes,
  removed unused undocumented endpoints, and tracked one ticket per ported
  endpoint.
- For non-mutating GET/HEAD traffic, old and new implementations executed
  in parallel and responses were compared while the old response remained
  authoritative. Mutating PUT/POST traffic required manual regression
  testing because it could not safely execute twice.
- Rollout flags allowed quick disabling of problematic ported endpoints.
- At completion, the public API codebase was deleted and the Strangler
  became a fully fledged BFF.

Use in the guide: evidence that “temporary” migration infrastructure needs
a completion budget and ownership, and that read/write traffic have
different verification mechanics.

## InfluxData — distribution is not inherently superior

Source: Logan Cox,
[Microservices to Monolith, Rebuilding Our Backend in Rust](https://www.influxdata.com/blog/rust-monolith-migration-influxdb/)
(updated 2025-07-28).

Claims supported:

- InfluxData moved core account and resource management APIs from Go
  microservices to a single Rust service to reduce infrastructure and
  development complexity.
- Their context mattered: one team, one backend service, one language, and
  customer Kubernetes environments including air-gapped deployments.
- They still used a Strangler-style migration: a Rust proxy in front of Go
  services, then endpoint-by-endpoint replacement.
- Rust integration tests first modeled behavior by calling the Go services;
  the same tests then had to pass against the Rust implementation.
- A five-person team delivered the project across three months. The post
  reports no downtime or functional regressions and does not publish
  performance figures.

Use in the guide: counterexample. The correct architectural direction can
be consolidation when the operational cost of distribution exceeds its
coordination benefit.

## Bjørndal et al. 2021 — monolith and microservice performance trade in different directions

Source: Nichlas Bjørndal, Luiz Araújo, Antonio Bucchiarone, Nicola Dragoni,
Manuel Mazzara and Schahram Dustdar,
[Benchmarks and performance metrics for assessing the migration to microservice-based architectures](https://doi.org/10.5381/jot.2021.20.2.a3),
Journal of Object Technology 20(2), 2021.

Claims supported:

- In the controlled Library-Service benchmark on consumer-grade hardware,
  the monolith handled more than 1.5× successful requests than the
  microservice version in the simple workload.
- In the separate cloud deployment, the reported scalability ratio was 0.83
  for the microservice version and 0.14 for the monolith as hardware
  resources increased. The paper describes that microservice ratio as over
  six times the monolith ratio.
- This is one small controlled system with synthetic workloads, not a
  general performance law.

Use in the guide: evidence that performance does not settle the migration
question by itself. Local throughput and horizontal scaling can favor
opposite architectures.
