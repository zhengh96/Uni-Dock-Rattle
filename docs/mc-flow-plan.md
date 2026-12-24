# MCFLOW01 · acceptance consumption before the next proposal

Verified Rattle CPU time share is unmeasured. This is an exposed synthetic
[UDR-R1](research-protocol.md) control-flow check at
`25be01218d1c406da75cc8cd09b997be07be392e`. Existing
[minimum results](proofs.md#chain-minima) start with a Boolean draw.
The pilot observer covers a fixed randomized molecular schedule. Neither
supplies the proposed composition with optional acceptance samples and
a warm start. Do not access molecular records or change the production tree.

## Fixed controls

Cross randomized versus warm initialization with 0, 1 and 24 requested
steps, with and without a single Gaussian anchor. Use one rigid carbon
initially at the origin in [−1,1]³ Å, an excluded distant receptor atom,
one chain at index 0, ligand ID 7, seed 1234567 and zero local iterations.
The anchor at the origin has strength −3 and squared width 0.75.
A rotation of this one-site ligand has zero radius. A translation on the
flat objective can change the pose without changing its energy.

Run the production `Search::chain` directly. For a plain development
export and one observed export compare every bit of the twelve returned
winners. In the observed export record every `Stream::unit`, inputs,
threshold when evaluated, decision bits from the actual `mc_step` call,
and successor energies and coordinates. Check each occurrence in order.
The driver tests the chain method itself, including the zero-step warm
branch that the outer command may bypass. Do not infer search quality,
cost or independence of streams.

## Discriminating outcomes

Expect 96 calls in total. Zero steps bypass local optimization and
acceptance. A positive randomized schedule first mutates then minimizes,
consuming one requested step without acceptance. A warm start first
minimizes the input and then compares all requested proposals.

Require a strict rise to take one sample even on rejection. Require no
acceptance sample on a tie or fall. Check the observed threshold against
the rounded host expression, require strict comparison to the unit word,
accept all non-rises and update the best only on strict improvement.
Check the complete stream advancement for this fixture including the
initial center and every mutation. Require both uphill outcomes, a
downhill step and an accepted tie with a changed current pose and retained
best. Preserve failed controls. Reject omissions, extra or shifted words,
incorrect comparisons and false tie replacements. No tuning or additional
seeds if a branch remains uncovered.

Compose the two Rattle return clauses with the recorded comparison
branches in AnTT. Separate the initial evaluation from the loop and
prove the consumption count against strict rises and the final minimum
over the same energy sequence. Explicitly state unproved host, random
stream and exponential assumptions. Require direct rejection of false
variants with concrete counterexamples. An instrumented export is a
separate executable. A Rust preview gives no native execution credit.
