"""Bibliography. EVERY entry was checked against its source (arXiv / ACL Anthology / ACM DL / NeurIPS proceedings / publisher) on
2026-12-05; only details confirmed there are stated (page numbers are given only where they were confirmed). Do not add an entry
without verifying it: nonexistent or wrong references are penalised (assignment rubric, Table 11)."""

REFS = {
    "uxagent": dict(
        authors="Y. Lu et al.", title="UXAgent: A system for simulating usability testing of web design with LLM agents",
        venue="arXiv preprint arXiv:2504.09407", year=2025,
        bibtex="@article{uxagent,\n  author = {Lu, Yuxuan and others},\n  title = {{UXAgent}: A System for Simulating Usability Testing of Web Design with {LLM} Agents},\n  journal = {arXiv preprint arXiv:2504.09407},\n  year = {2025}\n}"),
    "webarena": dict(
        authors="S. Zhou, F. F. Xu, H. Zhu, X. Zhou, R. Lo, A. Sridhar, X. Cheng, T. Ou, Y. Bisk, D. Fried, U. Alon, and G. Neubig",
        title="WebArena: A realistic web environment for building autonomous agents", venue="in Proc. ICLR, 2024, pp. 15585-15606", year=2024,
        bibtex="@inproceedings{webarena,\n  author = {Zhou, Shuyan and Xu, Frank F. and Zhu, Hao and Zhou, Xuhui and Lo, Robert and Sridhar, Abishek and Cheng, Xianyi and Ou, Tianyue and Bisk, Yonatan and Fried, Daniel and Alon, Uri and Neubig, Graham},\n  title = {{WebArena}: A Realistic Web Environment for Building Autonomous Agents},\n  booktitle = {Proc. ICLR},\n  year = {2024},\n  pages = {15585--15606}\n}"),
    "mind2web": dict(
        authors="X. Deng, Y. Gu, et al.", title="Mind2Web: Towards a generalist agent for the web",
        venue="in Advances in Neural Information Processing Systems (Datasets and Benchmarks Track), 2023", year=2023,
        bibtex="@inproceedings{mind2web,\n  author = {Deng, Xiang and Gu, Yu and others},\n  title = {{Mind2Web}: Towards a Generalist Agent for the Web},\n  booktitle = {Advances in Neural Information Processing Systems (Datasets and Benchmarks Track)},\n  year = {2023}\n}"),
    "genagents": dict(
        authors="J. S. Park, J. O'Brien, C. Cai, M. R. Morris, P. Liang, and M. Bernstein",
        title="Generative agents: Interactive simulacra of human behavior", venue="in Proc. ACM UIST, 2023, doi: 10.1145/3586183.3606763", year=2023,
        bibtex="@inproceedings{genagents,\n  author = {Park, Joon Sung and O'Brien, Joseph and Cai, Carrie and Morris, Meredith Ringel and Liang, Percy and Bernstein, Michael},\n  title = {Generative Agents: Interactive Simulacra of Human Behavior},\n  booktitle = {Proc. ACM UIST},\n  year = {2023},\n  doi = {10.1145/3586183.3606763}\n}"),
    "react": dict(
        authors="S. Yao, J. Zhao, D. Yu, N. Du, I. Shafran, K. Narasimhan, and Y. Cao",
        title="ReAct: Synergizing reasoning and acting in language models", venue="in Proc. ICLR, 2023, arXiv:2210.03629", year=2023,
        bibtex="@inproceedings{react,\n  author = {Yao, Shunyu and Zhao, Jeffrey and Yu, Dian and Du, Nan and Shafran, Izhak and Narasimhan, Karthik and Cao, Yuan},\n  title = {{ReAct}: Synergizing Reasoning and Acting in Language Models},\n  booktitle = {Proc. ICLR},\n  year = {2023},\n  note = {arXiv:2210.03629}\n}"),
    "greshake": dict(
        authors="K. Greshake, S. Abdelnabi, S. Mishra, C. Endres, T. Holz, and M. Fritz",
        title="Not what you've signed up for: Compromising real-world LLM-integrated applications with indirect prompt injection",
        venue="in Proc. ACM Workshop on Artificial Intelligence and Security (AISec), 2023, doi: 10.1145/3605764.3623985", year=2023,
        bibtex="@inproceedings{greshake,\n  author = {Greshake, Kai and Abdelnabi, Sahar and Mishra, Shailesh and Endres, Christoph and Holz, Thorsten and Fritz, Mario},\n  title = {Not What You've Signed Up For: Compromising Real-World {LLM}-Integrated Applications with Indirect Prompt Injection},\n  booktitle = {Proc. ACM Workshop on Artificial Intelligence and Security (AISec)},\n  year = {2023},\n  doi = {10.1145/3605764.3623985}\n}"),
    "hucollier": dict(
        authors="T. Hu and N. Collier", title="Quantifying the persona effect in LLM simulations",
        venue="in Proc. 62nd Annual Meeting of the ACL (Volume 1: Long Papers), 2024, pp. 10289-10307", year=2024,
        bibtex="@inproceedings{hucollier,\n  author = {Hu, Tiancheng and Collier, Nigel},\n  title = {Quantifying the Persona Effect in {LLM} Simulations},\n  booktitle = {Proc. 62nd Annual Meeting of the ACL (Volume 1: Long Papers)},\n  year = {2024},\n  pages = {10289--10307}\n}"),
    "wang2025": dict(
        authors="A. Wang, J. Morgenstern, and J. P. Dickerson",
        title="Large language models that replace human participants can harmfully misportray and flatten identity groups",
        venue="Nature Machine Intelligence, vol. 7, no. 3, pp. 400-411, 2025, doi: 10.1038/s42256-025-00986-z", year=2025,
        bibtex="@article{wang2025,\n  author = {Wang, Angelina and Morgenstern, Jamie and Dickerson, John P.},\n  title = {Large Language Models that Replace Human Participants Can Harmfully Misportray and Flatten Identity Groups},\n  journal = {Nature Machine Intelligence},\n  volume = {7},\n  number = {3},\n  pages = {400--411},\n  year = {2025},\n  doi = {10.1038/s42256-025-00986-z}\n}"),
    "judge": dict(
        authors="L. Zheng, W.-L. Chiang, et al.", title="Judging LLM-as-a-judge with MT-Bench and Chatbot Arena",
        venue="in Advances in Neural Information Processing Systems (Datasets and Benchmarks Track), 2023, arXiv:2306.05685", year=2023,
        bibtex="@inproceedings{judge,\n  author = {Zheng, Lianmin and Chiang, Wei-Lin and others},\n  title = {Judging {LLM}-as-a-Judge with {MT-Bench} and Chatbot Arena},\n  booktitle = {Advances in Neural Information Processing Systems (Datasets and Benchmarks Track)},\n  year = {2023},\n  note = {arXiv:2306.05685}\n}"),
    "rag": dict(
        authors="P. Lewis, E. Perez, D. Kiela, et al.", title="Retrieval-augmented generation for knowledge-intensive NLP tasks",
        venue="in Advances in Neural Information Processing Systems 33, 2020, arXiv:2005.11401", year=2020,
        bibtex="@inproceedings{rag,\n  author = {Lewis, Patrick and Perez, Ethan and Kiela, Douwe and others},\n  title = {Retrieval-Augmented Generation for Knowledge-Intensive {NLP} Tasks},\n  booktitle = {Advances in Neural Information Processing Systems 33},\n  year = {2020},\n  note = {arXiv:2005.11401}\n}"),
    "nielsen94": dict(
        authors="J. Nielsen", title="Enhancing the explanatory power of usability heuristics",
        venue="in Proc. ACM CHI '94, 1994, pp. 152-158, doi: 10.1145/191666.191729", year=1994,
        bibtex="@inproceedings{nielsen94,\n  author = {Nielsen, Jakob},\n  title = {Enhancing the Explanatory Power of Usability Heuristics},\n  booktitle = {Proc. ACM CHI '94},\n  year = {1994},\n  pages = {152--158},\n  doi = {10.1145/191666.191729}\n}"),
    "cohen60": dict(
        authors="J. Cohen", title="A coefficient of agreement for nominal scales",
        venue="Educational and Psychological Measurement, vol. 20, no. 1, pp. 37-46, 1960", year=1960,
        bibtex="@article{cohen60,\n  author = {Cohen, Jacob},\n  title = {A Coefficient of Agreement for Nominal Scales},\n  journal = {Educational and Psychological Measurement},\n  volume = {20},\n  number = {1},\n  pages = {37--46},\n  year = {1960}\n}"),
    "wilcoxon45": dict(
        authors="F. Wilcoxon", title="Individual comparisons by ranking methods",
        venue="Biometrics Bulletin, vol. 1, no. 6, pp. 80-83, 1945", year=1945,
        bibtex="@article{wilcoxon45,\n  author = {Wilcoxon, Frank},\n  title = {Individual Comparisons by Ranking Methods},\n  journal = {Biometrics Bulletin},\n  volume = {1},\n  number = {6},\n  pages = {80--83},\n  year = {1945}\n}"),
    "wcag22": dict(
        authors="World Wide Web Consortium (W3C)", title="Web Content Accessibility Guidelines (WCAG) 2.2",
        venue="W3C Recommendation, 5 October 2023. [Online]. Available: https://www.w3.org/TR/2023/REC-WCAG22-20231005/", year=2023,
        bibtex="@misc{wcag22,\n  author = {{World Wide Web Consortium (W3C)}},\n  title = {Web Content Accessibility Guidelines ({WCAG}) 2.2},\n  howpublished = {W3C Recommendation, 5 October 2023},\n  url = {https://www.w3.org/TR/2023/REC-WCAG22-20231005/},\n  year = {2023}\n}"),
}
