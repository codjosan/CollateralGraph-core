# CollateralGraph

An offline Python starter for valuing funds that own pieces of one another and for measuring how much of that value investors can withdraw. A simple example is a feeder worth 50 whose underlying pool can release only 1 to the feeder today. The same book can be marked, shocked and cleared for cash against the same ownership terms.

Requires Python 3.10 or later. All data is synthetic. Run the commands from the extracted `CollateralGraph` directory. The project uses the standard library and needs no package installation.

## Start here

```bash
python3 -m unittest discover -s tests -v
python3 -m collateralgraph inspect fixtures/mutual.json
python3 -m collateralgraph plan --profile full --seed 17
python3 -m collateralgraph generate --profile tiny --seed 17 tiny.json
```

The first command exercises the supplied infrastructure. The second reports direct external resources of 10 for A and 4 for B. The third fingerprints the entire benchmark input, including its 2,000 shocks. It runs before any solver implementation.

| Already runnable | Implementation work |
|---|---|
| Validated immutable books, exact JSON input, contract payoffs, one application of the valuation map | SCC decomposition and canonical dependency order |
| Synthetic portfolios, independent scenario stream, 11 hand-worked fixture books | Exact linear elimination, kernel extraction, bounded extremal clearing |
| Certificate envelope, JSONL writer and reader, portfolio accounting checks | Independent exact certificate checker |
| Look-through flow witness checks, investor-by-investor shock and cash conservation checks | Production of exposure, shock and horizon withdrawal reports |

The public entry points for the implementation work raise `NotImplementedError`. The milestone suites under `checks/` call those entry points directly. They start red and become executable regression coverage as the engine takes shape.

## Three build sessions

| Session | Build | First command and concrete outcome |
|---|---|---|
| 1. Graph and terms | Trace the supplied schema. Implement `components` in `graph.py`. Collapse strongly connected components and process issuers before owners. | `python3 -m unittest checks.test_graph -v`. The mutual holdings form one component. In the priority fixture, Issuer precedes Fund. |
| 2. Certified valuation | Implement `linear.solve_system` and `clearing.clear`. Assemble each SCC with previously solved incoming marks. Handle homogeneous families, rank inconsistency, priority changes and non-unique bounded fixed points. Produce proof data with each result. | `python3 -m unittest checks.test_clearing -v`. Return the exact mutual marks, the complete closed-cycle kernel and both bounded endpoints. |
| 3. Independent verification and stress | Implement `checker.verify` and the three functions in `reporting.py`. Check mutated proofs, look-through flows, liability transfers, simultaneous withdrawals and the full benchmark. | `python3 -m unittest discover -s checks -v`. Then run and independently replay the benchmark below. |

## Financial contract

All cash amounts use one fictitious numeraire. A state supplies a nonnegative settlement price for every external asset and the set of triggered liability events. Derivatives have scenario settlement values. The schema contains no volatility, discount curve or exercise-time dynamics.

| Primitive position | External settlement for units q, state price p and strike K |
|---|---|
| Spot | q × p |
| Limited-recourse loan | q × min(p, K) |
| Call receivable | q × max(p − K, 0) |
| Put receivable | q × max(K − p, 0) |

A vault pools its external receipts and the proceeds of its internal stakes. Each vault has an ordered list of liabilities. From the top, pay the smaller of the active face and the remaining resources. An event-gated liability has face zero when inactive. The last band is unconditional equity and receives the residual. A stake is a fraction of one named issuer band. Fractions for a band may add to one. Any unallocated fraction belongs to an end investor identified by the pair (issuer, band). A positive outside share keeps its reporting row even when its payout is zero.

Let e be direct external receipts, x gross vault resources, and P(j,k,x_j) the payout of band k at issuer j. The engine solves

    x_i = e_i + sum over stakes owned by i of share × P(j,k,x_j).

A graph edge runs from issuer to holder. A gross vault mark includes internal stakes. Only the outside portion of each band counts in net investor wealth. JSON fractions are exact strings such as `"31/7"`. Floats are invalid monetary inputs.

## Bounded and unbounded components

For a pure residual cycle the local equations are (I − H)x = b. Include the payout of already processed dependencies in b. A nonsingular block has one rational solution. For a consistent singular closed block, return a particular solution and a full kernel basis. In the supplied closed cycles the feasible nonnegative ray has least value zero and no finite greatest value. Encode each unbounded upper coordinate as JSON null. A positive external inflow trapped in a fully closed residual cycle makes the equations inconsistent. Reject the book/state with a valuation error.

For bounded clearing each supplied ceiling is a declared upper resource bound. Validate that the zero vector is a subsolution and the upper vector is a supersolution in the scenario, including each horizon. Propagate finite dependency endpoints separately when clearing downstream components. Unbounded generated blocks are isolated homogeneous residual cycles. The starter's defined domain requires finite bounding vectors for nonlinear components. Unsupported or inconsistent inputs must fail explicitly.

Iterate monotonically from both sides. Rational iteration can approach an answer forever. In `asymptotic.json`, iteration from zero gives 1, 3/2, 7/4 and so on. The exact answer is 2. Supply a finite termination method, for example an exact solve within an active affine region plus a justified branch and extremality check. A tolerance, iteration budget or repeated rounded value cannot establish equality. An optional visit order must genuinely control the order of cyclic coordinate visits when that iteration is used. It must preserve both endpoints.

## Certificate interface

`Certificate.wire()` carries the version, canonical book and state hashes, horizon, complete least and greatest maps and one proof per SCC. Use canonical component order and deterministic witness choices so successive runs emit identical bytes. `day=None` means marked settlement. Day zero is its own cash context.

Each component has sorted `members` and a `kind`. Use `linear_family` for the singular family, with a `kernel` list of rational vectors in member order. The implementation defines and documents the remaining component proof fields. A unique linear block needs exact equations, consistency and full rank. A family needs a feasible particular solution, kernel membership, basis independence, nullity and the claimed feasible endpoints or unbounded ray. Normalize the elimination basis by assigning one free coordinate to one and the others to zero, in ascending free-column order.

A fixed point alone proves feasibility. Two feasible points alone do not prove extremality. Provide independently checkable evidence that every feasible point lies between the reported endpoints. For small nonlinear SCCs one possible witness enumerates all closed affine waterfall regions. In each region, impose fixed-point equations, branch inequalities and domain bounds. Supply exact feasibility or infeasibility evidence and coordinate bounds for feasible regions. Shared boundaries may be covered twice. A monotone iteration proof is also valid if every acceleration step is justified and the endpoint is reached exactly. The benchmark keeps SCCs small.

`checker.verify(book, state, day, wire)` must work on decoded JSON using the schema, serialization code and standard library alone. Recompute the financial terms, input binding, component coverage and proof conditions. Raise `InvalidCertificate` on malformed, incomplete, stale or false certificates. The benchmark calls the checker on every serialized valuation before accepting the record.

## End-investor and liquidity reports

Use the least branch for investor reports. Exposure is a monetary attribution by underlying reference asset under a pro-rata mixing convention. At each vault, mix all incoming asset-tagged receipts in proportion to their marked amounts. Pass that mix to every paid band and then to each holder. At zero gross, every outgoing tagged flow is zero. Solve the routing equations through cycles. Supply vault-by-asset witnesses with the outside-holder matrix. The accounting audit checks each vault flow and investor cell as well as both matrix margins. This exposure has cash-value units. Shock sensitivity comes from full revaluation.

For each shock, revalue the whole state from the base, including event-gated priority claims. Report changes by outside holder and verify their sum equals the change in primitive external resources. A liability event can redistribute wealth even when the total change is zero.

For each withdrawal horizon, simulate a fresh simultaneous full redemption by all outside investors. A position provides zero cash before its available day and its marked payoff times recovery on and after that day. Re-clear the ownership network on the least branch using those proceeds. Apply the same priorities. Internal stakes cannot create fresh cash. Report marks, cash paid and shortfall for each investor, with the mark and cash certificates. Comparing horizons uses independent runs from the same opening book.

## Hand-worked cases

| Fixture | Expected result |
|---|---|
| mutual | A = 10 + B/2, B = 4 + A/4. Gross values 96/7 and 52/7. Outside wealth 72/7 and 26/7, totaling 14. |
| closed | A = B, B = A. Feasible marks (t,t) for t ≥ 0, kernel (1,1). Independent C remains 7. |
| unequal_cycle | A = A/2 + B, B = A/2. Canonical kernel (2,1). |
| inconsistent | A = 1 + B, B = A. No valuation exists. |
| bounded | A holds its entire senior band capped at 10. Every x from 0 to 10 is feasible. Endpoints 0 and 10. |
| mixed_bounds | A = min(A,10)/2 + B, B = min(A,10)/2. Endpoints (0,0) and (10,5). |
| asymptotic | A = 1 + min(A,10)/2. Both endpoints equal 2. |
| near_closed | A = 1 + 999999A/1000000. A is uniquely 1,000,000 and outside wealth is 1. |
| priority | With resources 8, the event switches penalty/senior/junior from 0/6/2 to 5/3/0. The feeder holds half the senior band. |
| options | With index 10, the loan, call and put pay 16, 3 and 8. At index 8, their total rises from 27 to 32. |
| locked | The feeder's mark is 50. It can withdraw 1 on days 0–29 and 151/4 from day 30 after the haircut. |

## Benchmark and replay

```bash
python3 -m collateralgraph benchmark --profile tiny --seed 17
python3 -m collateralgraph benchmark --profile full --seed 17 --certificates run.jsonl
python3 -m collateralgraph verify --profile full --seed 17 run.jsonl
```

| Profile | Vaults | Assets | Positions | Shocks | Expected certified records |
|---|---:|---:|---:|---:|---:|
| tiny | 8 | 4 | 40 | 8 | 13 |
| small | 32 | 10 | 160 | 64 | 69 |
| full | 200 | 40 | 1,000 | 2,000 | 2,005 |

Positions count primitive receivables and internal stakes together. Each run emits one base valuation, every shock and four withdrawal valuations (days 0, 7, 30 and 90). A separate input-order check occurs before recording. The full profile has four planted unbounded families, four bounded self-owned senior claims and additional cyclic vaults with both internal and outside owners. The generator uses a separate keyed sequence for scenario draws. With seed 17 the full book hash starts `02c68ada` and the scenario input hash starts `b9b43e83`.

For completion, both test directories must pass. Run the full benchmark twice and compare `stream_sha256`. Read the saved JSONL with the separate verify command and check its count and digest. The elapsed times may differ. The replay detects missing, reordered and extra rows and verifies each proof against the regenerated state.

Start with the tiny profile while changing the solver. Cache book topology and state-independent rational factorizations where applicable. Stream the full run and keep proof material local to an SCC. Dense global rational elimination per shock and enumeration of all portfolio-wide waterfall branches can dominate desktop time and memory. Writing JSONL is optional and storage depends on witness size. The full solver runtime will be measurable once all milestones pass.
