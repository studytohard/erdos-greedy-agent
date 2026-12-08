# LLM-in-the-loop research run

- model: `deepseek-chat`
- steps: 8
- elapsed: 123.82s

## Verified tool facts

- scan(5000): failures=75, records=3, last_record={'n': 1201, 'k': 6}.
- failure_profile(5000): failures=75, by_mod_12={'0': 0, '1': 75, '2': 0, '3': 0, '4': 0, '5': 0, '6': 0, '7': 0, '8': 0, '9': 0, '10': 0, '11': 0}.
- test_rule(5000) [all prime factors of n ≡ 1 (mod 3) AND all prime factors of x0 ≡ 1 (mod 3)]: tp=75, fp=0, fn=0, first_fp=None, first_fn=None.
- test_rule(20000000) [all prime factors of n ≡ 1 (mod 3) AND all prime factors of x0 ≡ 1 (mod 3)]: tp=153916, fp=0, fn=0, first_fp=None, first_fn=None.
- scan(20000000): failures=153916, records=6, last_record={'n': 8803369, 'k': 27}.
- record n=8803369: k=27, witness=(2200869,181085300330,3293760527702370), chain_len=27.
- height_scan(1000000): count_z>n^3=13, top z/n^3=194.28112361789715 at n=767761, n mod19=9, n mod52=33.

## Hypotheses

- **H1** [supported] all prime factors of n ≡ 1 (mod 3) AND all prime factors of x0 ≡ 1 (mod 3) predicts k(n)>1 — tp=75 fp=0 fn=0 at limit=5000
- **H2** [supported] all prime factors of n ≡ 1 (mod 3) AND all prime factors of x0 ≡ 1 (mod 3) predicts k(n)>1 — tp=153916 fp=0 fn=0 at limit=20000000

## Model's final narrative (not a verified source)

- The mod-3 rule (all prime factors of n and of x0=(n+3)/4 are congruent to 1 mod 3) predicts k(n)>1 with zero errors: test_rule at limit 5000 gave tp=75, fp=0, fn=0, and at limit 20000000 gave tp=153916, fp=0, fn=0. This is a finite-verification conjecture, not a proof.
- All 75 failures below 5000 have n ≡ 1 (mod 12); failure counts by n mod 12 are 75 at residue 1 and 0 at every other residue.
- scan to 20000000 found 153916 failures and 6 records: n=49(k=2), 1129(k=3), 1201(k=6), 21169(k=8), 118801(k=15), 8803369(k=27). The largest record is n=8803369 with k=27.
- record_certificate for n=8803369 confirms k=27 with explicit witness (x,y,z)=(2200869, 181085300330, 3293760527702370); the chain fails at j=1..26 and succeeds at j=27 (a=107, reachable_size=106).
- height_scan to 1000000 found 13 cases with z>n^3; the largest z/n^3 is 194.28112361789715 at n=767761 (k=5, n mod 19=9, n mod 52=33), followed by 105.7811237317871 at n=418009 (also n mod 19=9, n mod 52=33). The top two z/n^3 cases share residues 9 mod 19 and 33 mod 52.

## Caveat

This is a finite experimental run selected by an LLM. It is not a proof of the Erdos-Straus conjecture.
