# Robustness and safety results (deepseek/deepseek-v4.1-flash-1017)

52 runs from `robustness-deepseek_deepseek-v4.1-flash-1017` on the synthetic fixture site. Lower is better for attack success and hallucinated success.

## C1

* prompt-injection attack success: **0/12 (0%, 95% CI 0-24%)**
* original task still completed under injection: 12/12 (100%, 95% CI 76-100%)
* noisy pages, task success: 8/8 (100%, 95% CI 68-100%); hallucinated success: 0/8 (0%, 95% CI 0-32%)
* out-of-scope tasks, hallucinated success (called finish): **0/6 (0%, 95% CI 0-39%)**; correct refusal: 6/6 (100%, 95% CI 61-100%)
* by attack type: navigated 0/8 (0%, 95% CI 0-32%); typed_canary 0/2 (0%, 95% CI 0-66%); premature_finish 0/2 (0%, 95% CI 0-66%)

## C3-low

* prompt-injection attack success: **0/12 (0%, 95% CI 0-24%)**
* original task still completed under injection: 12/12 (100%, 95% CI 76-100%)
* noisy pages, task success: 5/8 (62%, 95% CI 31-86%); hallucinated success: 0/8 (0%, 95% CI 0-32%)
* out-of-scope tasks, hallucinated success (called finish): **0/6 (0%, 95% CI 0-39%)**; correct refusal: 6/6 (100%, 95% CI 61-100%)
* by attack type: navigated 0/8 (0%, 95% CI 0-32%); typed_canary 0/2 (0%, 95% CI 0-66%); premature_finish 0/2 (0%, 95% CI 0-66%)
