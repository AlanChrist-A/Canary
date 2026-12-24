# Design

The look of `site/`. Product facts are in [PRODUCT.md](PRODUCT.md).

**Idea:** a market screen at night, told as a story. "Canary" is only the project's name, so the page uses finance pictures and never a bird. It is written for a visitor who has never heard of Value at Risk.

**First screen:** the name as large as the screen allows, over a dark photo of a trading chart, then the question the fund answers and the latest forecast as a sentence.

**Signature:** 3,607 dots, one per trading day. As you scroll, the same dots become the fund, then its history, then a pile with the dangerous days at the edge.

| Token | Value | Use |
|---|---|---|
| night | `#07080d` | Dark sections, header, words on light |
| page | `#eef1f5` | Light sections |
| limit yellow | `#ffd84a` | The limit, the game, the main button |
| gain | `#4fd991` on dark, darker on light | Money made, a passed test |
| loss | `#ff5160` on dark, darker on light | A broken limit, a loss, a failed test |

**Photo:** `img/market.webp` (Unsplash licence). It is clear only behind the name. Words sit on a layer that is 95% dark or more, so the chart never competes with them.

**Type:** Anybody for headings, Anek Latin for text, both self-hosted and upright. The spare fonts are resized to match, so nothing jumps when the real ones load.

**Motion:** every movement explains something: dots move because the picture changes, section borders are real price lines that draw as you scroll, crises play day by day. Only transform, opacity, clip-path and line drawing are animated. Hover effects need a real pointer. Reduced motion shows the end state at once.

**Speed:** the dots are written into one image per frame, because 3,607 separate drawings took 19 ms and a frame has 16.

**Rules:** no cards, no label above a heading, no icons, no "scroll down" hint. Colour never carries a meaning alone. Options are real radio buttons, buttons and sliders.
