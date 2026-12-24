# UDR-MIXWORK01 • count contacts independently of elapsed time

We have already seen the [MIX01](profile-attribution-plan.md) proximity
pattern. Freeze this diagnostic before receiving any cross-version work
comparison. Use the same A and B source revisions, Work2 instrumentation
and ordinary MIX01 requests for the three systems. Run a single thread
on a separate CPU. Never substitute diagnostic time into MIX01.

1. Compare the two work-only observers against the two ordinary replies.
   Compare the entire work2 streams including accepted values, RNG
   positions, trial counts, Cartesian counts, stops, selected chains and
   refinement. Require all counted programs to match ordinary output.
2. In independent source exports add counts inside the two Cartesian
   loops. Record candidate visits, contacts passing the cutoff, contacts
   with nonzero represented radius and energy bits per evaluation. Retain
   separate external and internal counts. An external accepted contact
   with nonzero radius enters the divide branch of radial_projection.
   Count both the normal and the zero radius paths. Never charge the
   internal contacts to the external projection sites.
3. Retain every line and compare per-evaluation counts and energies,
   not just pooled totals. Require the interleaved work records after
   dropping only contact counters to equal the work-only diagnostics.
   Stop on a missing observer, malformed row, mismatch with the ordinary
   output, incomplete trace or timeout (300 seconds per invocation).
   Preserve both sides of cross-version disagreements, report their
   first index and do not presume identical work from equal output.
4. Report the **whole numerical program** user seconds per Cartesian
   evaluation or per contact as amortized costs using uninstrumented time
   only. A PC-weighted ratio per call is sensitive to code layout and
   cannot measure the latency of the divide or prove a speedup.

The review assumes the source-to-instruction map and observes counters
in separate binaries. It does not prove instruction counts in an
unmodified image. No search or optimizer defaults change.
