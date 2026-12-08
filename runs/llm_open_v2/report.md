# LLM-in-the-loop research run

- model: `deepseek-chat`
- steps: 8
- elapsed: 12.68s

## Verified tool facts

- scan(5000): failures=75, records=3, last_record={'n': 1201, 'k': 6}.
- failure_profile(5000): failures=75, by_mod_12={'0': 0, '1': 75, '2': 0, '3': 0, '4': 0, '5': 0, '6': 0, '7': 0, '8': 0, '9': 0, '10': 0, '11': 0}.
- test_rule(5000) [all prime factors of n ≡ 1 (mod 3) AND all prime factors of x0 ≡ 1 (mod 3)]: tp=75, fp=0, fn=0, first_fp=None, first_fn=None.
- test_rule(100000) [all prime factors of n ≡ 1 (mod 3) AND all prime factors of x0 ≡ 1 (mod 3)]: tp=1133, fp=0, fn=0, first_fp=None, first_fn=None.
- scan(200000): failures=2142, records=5, last_record={'n': 118801, 'k': 15}.
- record n=118801: k=15, witness=(29715,59875704,84724121160), chain_len=15.
- height_scan(200000): count_z>n^3=5, top z/n^3=4.160116260961901 at n=44641, n mod19=10, n mod52=25.

## Hypotheses

- **H1** [supported] all prime factors of n ≡ 1 (mod 3) AND all prime factors of x0 ≡ 1 (mod 3) predicts k(n)>1 — tp=75 fp=0 fn=0 at limit=5000
- **H2** [supported] all prime factors of n ≡ 1 (mod 3) AND all prime factors of x0 ≡ 1 (mod 3) predicts k(n)>1 — tp=1133 fp=0 fn=0 at limit=100000

## Model's final narrative (not a verified source)

- scan(5000): 75 failures, all with n ≡ 1 (mod 12); distribution k=1:4924, k=2:63, k=3:7, k=4:3, k=6:2; records n=49(k=2), 1129(k=3), 1201(k=6).
- failure_profile(5000): all 75 failures have n ≡ 1 (mod 12); sample x0 values are prime or have factors like 7,13,19,43,61,79,103,109,139,151, many ≡ 1 (mod 3).
- test_rule: the rule 'every prime factor of n ≡ 1 (mod 3) AND every prime factor of x0 ≡ 1 (mod 3)' predicts k(n)>1 with tp=75, fp=0, fn=0 at limit 5000, and tp=1133, fp=0, fn=0 at limit 100000 — perfect separation on tested ranges (conjecture, not proof).
- scan(200000): 2142 failures; records n=49(k=2), 1129(k=3), 1201(k=6), 21169(k=8), 118801(k=15).
- record_certificate(118801): k=15, explicit witness (x,y,z)=(29715, 59875704, 84724121160), chain a=3,7,11,...,59 with success at j=15 (a=59).
- height_scan(200000): 5 cases with z>n^3; largest z/n^3 = 4.1601 at n=44641 (k=3, n mod 19=10, n mod 52=25); next 1.7242 at n=66529 (k=5).

## Caveat

This is a finite experimental run selected by an LLM. It is not a proof of the Erdos-Straus conjecture.
