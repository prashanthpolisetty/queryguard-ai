# A 30-minute walkthrough

Spend five minutes showing the API, ten tracing a request from registration to answer, five examining a refusal, five on tests and five on a small change. Practice these questions aloud.

1. **Why text to SQL?** A relational engine already understands filters, joins, dates and aggregates. Queries run against current records without copying them into a second index.
2. **What happens on connection?** Validate the URL, resolve and check the destination, open an async engine, discover accessible metadata and return a random ID.
3. **Where do the keys come from?** Information schema supplies columns and types. PostgreSQL catalogs add constraints, ordered key pairs and descriptions.
4. **How do composite joins work?** Each edge contains all source and target column pairs. The builder combines them with AND and the validator checks the entire set.
5. **What if foreign keys are absent?** Test compatible names and types against a unique target. An unmatched non-null value rejects the candidate. Even a passing match can be accidental.
6. **How do you choose tables?** Compare message words against identifier tokens, take a bounded subset and add intermediate tables along graph paths.
7. **What if two paths exist?** Breadth-first search picks a shortest path. A future improvement would rank paths by relationship intent and refuse unresolved ties.
8. **How do you separate tenants?** Each source owns a pool and metadata. A session key includes both source and session IDs. These random capabilities do not establish user identity.
9. **What is stored between turns?** Short-lived customer terms, reference and intent information. Prices, quantities, dates and statuses are read again.
10. **How does a follow-up replace a filter?** The resolver recognizes an elliptical turn, copies earlier filters and replaces dimensions explicitly mentioned. A new city removes a prior branch.
11. **How does Hinglish work?** Local phrase normalization maps common price and stock expressions. Number parsing expands quantities such as 40k. This is limited language coverage.
12. **What happens with spelling mistakes?** The resolver probes matching public labels and uses RapidFuzz to score candidates. Ambiguous entity matches are refused.
13. **Why LangGraph?** Its conditional edges show exactly when to classify, retrieve, request a plan and verify. It has no unbounded agent loop.
14. **When is Gemini called?** Only for an unsupported local plan with a configured key. Common lookups run without provider traffic.
15. **What does the provider receive?** A masked task, filtered identifiers, types and allowed relationships. Customer values are bound locally. No result sets, credentials or database errors are sent.
16. **How is the model response checked?** Pydantic requires a typed plan. Bind names, table references, projected evidence and SQL structure are checked before release.
17. **Why avoid a SQL prefix check?** A nested mutation can hide in a query that otherwise looks like a read. The AST allowlist checks every node and traverses scopes.
18. **What other safeguards matter?** A least-privilege role, transaction read-only mode, timeout, restricted search path, destination checks, pool limits and a bounded result window.
19. **How do you repair failures?** The next plan gets a sanitized category, earlier generated SQL and the original masked task. A repair must pass the same checks. Two corrections are the maximum.
20. **How do you prevent stale inventory?** Re-query the current inventory relationship. Exclude transaction lines from inventory candidates. A regression test catches the earlier quantity mix-up.
21. **How is zero different from missing?** Zero is evidence for a negative. Missing rows can mean a typo, filter problem or missing data, so they do not establish unavailability.
22. **How are totals verified?** SQL or Python computes them, with Decimal for rounded percentages. The claim checker replays the calculations. Historical line prices take priority over today's catalog.
23. **How are policies interpreted?** Fetch the applicable policy by topic. Apply recognized thresholds or date conditions locally and quote the relevant rule. Complex exceptions may require a person.
24. **What does coverage really mean?** It is the fraction of recorded claims that match their evidence or replay. It is not a probability of correctness. Incorrect joins can still yield real values.
25. **When do you hand off?** For private requests, actions, disputes, unsupported answers, timeouts or insufficient evidence. Eligibility can be explained without performing the action.
26. **What controls latency?** Reused pools, cached metadata, bounded reads, optional provider calls and a 25-second request deadline. Concurrent sessions share pool capacity.
27. **How did you test generalization?** An independent lodging schema uses vacancy flags. The academy schema uses seat counts and an inferred link. Both use the same deployed code path.
28. **How reliable is the score?** It is a local estimate using required facts, API checks, workbook comparisons and review. Hidden data and organizer judgments can differ.
29. **What breaks when scaling horizontally?** Registration and session state live in one process. A load balancer would need source-aware routing or a compliant shared design.
30. **What small change would you demonstrate?** Add a synonym in the normalizer with a failing test first. Rerun the unit and practice suites. During the freeze use a separate walkthrough copy and leave the submission untouched.
