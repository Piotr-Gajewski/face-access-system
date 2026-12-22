# Model card: <model> <version>

Template for one model file of the [model registry](README.md). Copy it to `docs/models/<model>.md`, replace every `<...>`, link the card from its row in the registry, and remove this paragraph.

Every fact comes from a primary source: the repository of the model at the pinned commit, the authors' paper, or a result file of this repository. Write "unknown" for what no primary source says, and name where it was looked for. Label figures that the authors report as theirs.

Sources checked: <YYYY-MM-DD>

## Model

| | |
|---|---|
| Name and version | <name> <version>, file `<filename>` |
| Role | <what it does in the system, e.g. face detection> |
| Variant | <K or S, and the defence layer if any> |
| Architecture | <network or algorithm, with a link to the paper> |
| SHA-256 | `<checksum>`, the same as in the [registry](README.md#registry) |

## Intended use

<What the model is used for in this project: the step of the verification flow or experiment, the input it gets (image size, colour, cropped or whole frame) and the output that is used.>

## Out-of-scope use

<Uses that this project does not support or that the source rules out, e.g. identification of people in public spaces, decisions without the server, images unlike the training data.>

## Source and licence

- Source: <link to the file at the pinned commit>
- Licence: <name, link to the licence text at the same commit>
- Redistribution: <whether the licence allows the weights in a container image, and what must come with them>
- Conditions or restrictions: <attribution, non-commercial clauses, none>

## Training data

- Data set: <name and link, or "unknown">
- Where it was looked for: <README, paper, training repository, with links>
- Overlap with evaluation data: <e.g. whether identities may also be in LFW; "unknown" if not stated>
- Licence of the data set, if it constrains the model: <...>

## Evaluation

| Data | Metric | Result | Source |
|---|---|---|---|
| <data set and protocol> | <metric> | <value> | [result file](../../experiments/results/<file>.json) |
| <data set> | <metric> | <value> (authors' figure) | <link to the paper or README> |

<How our evaluation differs from the authors', if it does.>

## Limitations and risks

- Input conditions: <e.g. near-infrared images, low light, small or turned faces, occlusion>
- Differences between demographic groups: <measured differences, or what is known from the authors or other studies; "not measured" if so>
- Attacks: <known weaknesses against presentation or injection attacks>
- Other: <runtime, determinism, version of the runtime library>
