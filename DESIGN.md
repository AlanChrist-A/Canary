# Design

The look of `site/`. Product facts are in [PRODUCT.md](PRODUCT.md).

**Idea:** a green account book. The page's main object is the record itself: one hanging line per trading day, one ruled row per year. It refuses the usual dashboard of number cards.

**First screen:** the question the fund answers, beside the latest forecast written as a sentence. The top of the record is visible below it.

**Signature:** a loss that breaks the limit is drawn in red and to scale, so in a bad month it runs down through the rows below. Changing the method redraws the same days against another limit.

| Token | Value | Use |
|---|---|---|
| cover | `#0f4a35` | Header, footer, the selected option, gains |
| page, leaf | `#f6faf7`, `#e6f0ea` | Background, tinted band |
| rule, mark | `#c3d6cb`, `#6f9583` | Ruled lines, ordinary days |
| ink, ink-2 | `#14241c`, `#47594f` | Text, secondary text |
| red | `#c0261a` | Only a broken limit, a failed test or a loss |

**Type:** Libre Franklin, self-hosted, 400 to 800. Fixed sizes: 2.75, 1.75, 1.19, 1 rem (smaller headings on phones). Numbers in columns use tabular figures.

**Motion:** one movement, 260 ms, when the method changes. It starts from what is on screen, and keyboard use and reduced motion skip it. Buttons shrink to 0.97 when pressed.

**Rules:** no cards, no label above a heading, no icons. Colour never carries a meaning alone: a break also has a round end and a count. Options are real radio buttons, buttons and sliders. New sections use the same rules, rows and page width.
