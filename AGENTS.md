<!-- Save as .cursor/rules/anti-slop.mdc as is. For AGENTS.md, delete the front matter above. -->
# Anti-slop rules

Apply this to everything you write in this repo: code, comments, commit and PR text, README and docs, game or UI strings, store and contest copy. Run the pass before you finish, every time.

<!-- slopcheck:off -->
## Hard rules
- No em dashes (U+2014) and no en dashes (U+2013) anywhere, in code strings, comments and docs. Use a period, comma, colon, parentheses, "to" or a hyphen.
- Never write the word "quietly". Never leave model residue (citation tokens, "Here is the revised version", "I hope this helps"), placeholders (lorem ipsum, [Insert X], TODO implement) or invented facts, numbers, quotes, reviews or testimonials.
- The brand is "Brief Factory", written in full. No personal names, initials or personal emails in public text, package metadata or git author fields.
- Plain, specific language. Name the actor, number, file or consequence. If you cannot, cut the sentence.

## Words to avoid
Stock openers and closers: in today's fast-paced, it's worth noting, here's the thing, let's dive in, in conclusion, to sum up, stay tuned.
Hype: cutting-edge, groundbreaking, seamless, world-class, game-changer, production-ready, battle-tested, unlock your potential.
Verbs: leverage, utilize, facilitate, foster, empower, harness, streamline, elevate, showcase, underscore, delve.
Adjectives: robust, comprehensive, pivotal, vibrant, meticulous, intricate, nuanced, compelling, actionable.
Watch in context: realm, ecosystem, landscape, journey, tapestry, testament, genuinely, essentially, actually.

## Structures to avoid
- "Isn't X, it's Y", "not just X but Y", stacked fragments for drama, a punchline ending on every paragraph, "The result?" setups.
- "Most teams get this wrong", "everyone knows", "research shows" with no source.
- Tidy morals after examples, marketing hooks ("whether you're a..."), emoji bullets, bold on every term, Title Case Headings, a heading over every two sentences.
- Three paragraphs in a row opening the same way, or every sentence the same length.

## Code, comments and docs
- Comments explain why, not what. Delete comments that restate the code or the function name. No "robust" or "secure" comments without a check behind them.
- Generic names (Manager, Helper, Util, Processor, Wrapper, handleData) are banned. Name the real thing.
- No abstraction without a second use: no single-implementation interfaces, pass-through wrappers, unused config flags or exports.
- Never swallow errors: no empty catch, no fake success, no default data that hides a failure.
- Remove defensive checks the types or the caller already guarantee. Keep checks at real boundaries.
- Tests cover failures, boundaries and bad input, not only the happy path. No debug prints left behind.
- README says what it is, how to run it, how to test it, and what is missing. No badge walls or adjective lists.

## UI and game copy
- Labels name the action. Errors say what happened and what to do next. Show empty, loading, error and mobile states.
- Restrained, art-directed design. No default purple gradients, cards inside cards, centered-everything layouts, glow effects, fake metrics, fake avatars or invented logos.

## Check before finishing
1. If scripts/slopcheck.py exists, run: python3 scripts/slopcheck.py README.md docs src --code
   Fix every HARD hit. Re-run until HARD is 0. Explain any SOFT hit you keep on purpose.
2. If it does not exist, run this fallback and fix what it prints:
   grep -rnP "\x{2014}|\x{2013}|quietly|oaicite|lorem ipsum" --include="*.md" --include="*.html" --include="*.js" --include="*.ts" --include="*.tsx" --include="*.py" --include="*.json" . --exclude-dir=node_modules --exclude-dir=.git --exclude-dir=dist
3. Also run the project's own build and tests. A copy edit must not change behavior.
4. In your final message, list files checked, HARD and SOFT counts, and anything left on purpose.
<!-- slopcheck:on -->
