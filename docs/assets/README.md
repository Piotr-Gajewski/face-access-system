# Assets

Images used by the README and the documentation. This is the only directory where the pre-commit hooks allow images ([Local checks](../../CONTRIBUTING.md#local-checks)). Never put photos or recordings of people here.

| File | Content |
|---|---|
| `architecture.mmd` | Source of the planned architecture diagram, in Mermaid |
| `architecture-light.png`, `architecture-dark.png` | The diagram rendered for GitHub's light and dark themes; the [README](../../README.md#planned-architecture) shows the one that matches the reader's theme |

## Regenerating the architecture diagram

The README shows rendered images instead of a live Mermaid block. GitHub renders Mermaid with its own version and fonts, so the layout can change without notice, and Mermaid has no option to align a subgraph title.

After a change to `architecture.mmd`, render both images from the repository root, look at them in both themes and commit them together with the source:

```sh
npx -y @mermaid-js/mermaid-cli@12.2.0 -i docs/assets/architecture.mmd -o docs/assets/architecture-light.png -s 2 -b transparent
npx -y @mermaid-js/mermaid-cli@12.2.0 -i docs/assets/architecture.mmd -o docs/assets/architecture-dark.png -s 2 -b transparent -t dark
```

- The first run downloads a headless Chrome into `~/.cache/puppeteer`. On Ubuntu it needs the system libraries `libnss3`, `libnspr4` and `libasound2t64`.
- The title of the server box is moved to its top-left corner by non-breaking spaces (`#160;`) after it. If it moves away from the corner, change their number.
