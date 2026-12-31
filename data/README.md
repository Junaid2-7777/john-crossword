# Reading editions

Each file under `news/` is a gzip-compressed JSON snapshot. It includes the title, full **Regular mode** text, publication and update times, source page URL and reference links for each included story. The standfirst appears once unless it is already in the text. Citation numbers, headings and extra spaces have been removed. The assigned topics, extracted terms, clues and puzzle layouts are our adaptations.

The original writing belongs to [AllIndia.news](https://allindia.news/). Their [reuse notice](https://allindia.news/license/) covers original stories under [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). Every article has its own credit link in `articles[].url`. The app exposes these even for stories that do not make the crossword. This material is separate from the repository's MIT software licence. No endorsement is implied.

We restrict collection to original English articles with a matching byline. We exclude embedded assets, detected quotations and personal contact details. We retain **links** to references. Linked reports, syndicated feeds, art and third-party material remain with their respective owners. A checked date and a link establish provenance. The publisher can make mistakes and its live story may later change.

Run `python -m news.acquire YYYY-MM-DD` for a private raw cache and `python -m news.edition YYYY-MM-DD` to prepare a local edition. Use an actual available date in those commands. The second step refuses to replace an existing edition with different content. Normal play is fully offline.
