# Changelog

## [0.3.0](https://github.com/Piotr-Gajewski/face-access-system/compare/v0.2.0...v0.3.0) (2026-12-29)


### Features

* add the model registry and one verified download of the weights ([#133](https://github.com/Piotr-Gajewski/face-access-system/issues/133)) ([e2dd57f](https://github.com/Piotr-Gajewski/face-access-system/commit/e2dd57fcca2e51c81b76e0403ab619c7eef2cd03))
* **biometric-service:** add the face embedding endpoint for variant S ([#150](https://github.com/Piotr-Gajewski/face-access-system/issues/150)) ([710d7e2](https://github.com/Piotr-Gajewski/face-access-system/commit/710d7e2825051747cddc0ab8e05984c12baede14))
* **biometric-service:** analyse images with a bounded pool of models ([#154](https://github.com/Piotr-Gajewski/face-access-system/issues/154)) ([7c15422](https://github.com/Piotr-Gajewski/face-access-system/commit/7c15422c87c2ee6f4873f5bc267101d7a3a9ab3e))
* **experiments:** add the protocol and code of the YuNet threshold experiment ([#136](https://github.com/Piotr-Gajewski/face-access-system/issues/136)) ([d3a757c](https://github.com/Piotr-Gajewski/face-access-system/commit/d3a757ce764c5bf0d013f2a35cc1f319fe6547aa))
* **face-analysis:** use the YuNet score threshold of 0.8 chosen on LFW ([#145](https://github.com/Piotr-Gajewski/face-access-system/issues/145)) ([5ae0c0b](https://github.com/Piotr-Gajewski/face-access-system/commit/5ae0c0b5bc5dc31bf2c653598a84311bc5c204a6))


### Bug Fixes

* **deps:** keep one uv minor line with required-version ([#130](https://github.com/Piotr-Gajewski/face-access-system/issues/130)) ([9afe5e3](https://github.com/Piotr-Gajewski/face-access-system/commit/9afe5e34fa12c6ab6084cc24b679556547388fab))
* **scripts:** do not end pipes in grep -q in github-setup.sh ([#148](https://github.com/Piotr-Gajewski/face-access-system/issues/148)) ([8803517](https://github.com/Piotr-Gajewski/face-access-system/commit/88035175a2170133c1a347a9ea7db15e9856b9a3))


### Documentation

* add model cards for YuNet, SFace and the Haar cascade ([#135](https://github.com/Piotr-Gajewski/face-access-system/issues/135)) ([da91203](https://github.com/Piotr-Gajewski/face-access-system/commit/da91203ae4384cddaf7b9dcea57c3ff8d98d2dea))
* **experiments:** report the chosen YuNet threshold from the ten folds only ([#138](https://github.com/Piotr-Gajewski/face-access-system/issues/138)) ([00d826c](https://github.com/Piotr-Gajewski/face-access-system/commit/00d826c64ed17559ebbc7ce1ad0eccf7282520f2))
* **experiments:** say what is reported when the YuNet threshold stays 0.90 ([#140](https://github.com/Piotr-Gajewski/face-access-system/issues/140)) ([4959dec](https://github.com/Piotr-Gajewski/face-access-system/commit/4959dec70a7bf374bed0621d9eb8a96695358ae5))
* keep the LFW protocol commit and require protocols on main before the run ([#132](https://github.com/Piotr-Gajewski/face-access-system/issues/132)) ([2511e13](https://github.com/Piotr-Gajewski/face-access-system/commit/2511e139a5612a12f4d60929fa1c6135c6618711))
* link the model download from the experiment instructions ([#134](https://github.com/Piotr-Gajewski/face-access-system/issues/134)) ([7168425](https://github.com/Piotr-Gajewski/face-access-system/commit/7168425b857294d3364e17f1e72d73a56b4f1d9b))


### Tests

* **biometric-service:** find any part of the image in logs and errors ([#156](https://github.com/Piotr-Gajewski/face-access-system/issues/156)) ([7d22e04](https://github.com/Piotr-Gajewski/face-access-system/commit/7d22e04258e6edcbd20830caa2666d90fb2b8c9c))


### Continuous Integration

* **ai-review:** review every pull request with Opus ([#149](https://github.com/Piotr-Gajewski/face-access-system/issues/149)) ([843ad37](https://github.com/Piotr-Gajewski/face-access-system/commit/843ad375f36da6e08a7c69779e6dd6f9778e774d))
* bump googleapis/release-please-action from 5.0.2 to 5.0.3 in the github-actions group ([#131](https://github.com/Piotr-Gajewski/face-access-system/issues/131)) ([dfe4b05](https://github.com/Piotr-Gajewski/face-access-system/commit/dfe4b0522b171626616a12efdb0b0aed1de03a21))
* bump the github-actions group with 2 updates ([#124](https://github.com/Piotr-Gajewski/face-access-system/issues/124)) ([cad3774](https://github.com/Piotr-Gajewski/face-access-system/commit/cad377417d90a287d268602227a00a899fca36d9))
* bump the github-actions group with 2 updates ([#143](https://github.com/Piotr-Gajewski/face-access-system/issues/143)) ([8952a78](https://github.com/Piotr-Gajewski/face-access-system/commit/8952a78964c0359712c838ae68c91fd0ff8b72d0))


### Chores

* add risk labels for tickets and shorten the agent instructions ([#139](https://github.com/Piotr-Gajewski/face-access-system/issues/139)) ([42dc3a3](https://github.com/Piotr-Gajewski/face-access-system/commit/42dc3a3f6e384cd0d1309dd69014b900b03a1b46))
* bump https://github.com/astral-sh/ruff-pre-commit from v0.17.6 to 0.17.7 in the pre-commit group ([#125](https://github.com/Piotr-Gajewski/face-access-system/issues/125)) ([869e0e3](https://github.com/Piotr-Gajewski/face-access-system/commit/869e0e379350af68cc65238d7ea7e0a78697f1aa))
* bump https://github.com/astral-sh/uv-pre-commit from 0.13.13 to 0.13.15 in the uv group across 1 directory ([#123](https://github.com/Piotr-Gajewski/face-access-system/issues/123)) ([b8c9d05](https://github.com/Piotr-Gajewski/face-access-system/commit/b8c9d05fc7e1d66e892a05432bea9e5fd9bf68cd))
* bump the pre-commit group across 1 directory with 3 updates ([#144](https://github.com/Piotr-Gajewski/face-access-system/issues/144)) ([b1fcbfe](https://github.com/Piotr-Gajewski/face-access-system/commit/b1fcbfe35140c205a5f4a41f3bdf1392f2d5971e))
* let a subagent write the tests independently of the code ([#152](https://github.com/Piotr-Gajewski/face-access-system/issues/152)) ([56abd7e](https://github.com/Piotr-Gajewski/face-access-system/commit/56abd7e12ba89d53b2981ef402516645a632588e))

## [0.2.0](https://github.com/Piotr-Gajewski/face-access-system/compare/v0.1.1...v0.2.0) (2026-12-20)


### Features

* **biometric-service:** add the service skeleton as a uv workspace ([#94](https://github.com/Piotr-Gajewski/face-access-system/issues/94)) ([e1d7942](https://github.com/Piotr-Gajewski/face-access-system/commit/e1d7942ce8ed96cc22d5bc3d0f386ce2d563854a))
* **experiments:** add the LFW baseline for recognition variants K and S ([#113](https://github.com/Piotr-Gajewski/face-access-system/issues/113)) ([dc5c3e8](https://github.com/Piotr-Gajewski/face-access-system/commit/dc5c3e8f61e16592aba31dd430aeef4affdee46d))


### Bug Fixes

* **deps:** give Dependabot pull requests our labels and uv its own group ([#110](https://github.com/Piotr-Gajewski/face-access-system/issues/110)) ([1335169](https://github.com/Piotr-Gajewski/face-access-system/commit/1335169e9350f5b9a838fcb8ebb34a1465a6bcde))
* **deps:** keep Dependabot from proposing uv_build apart from uv ([#105](https://github.com/Piotr-Gajewski/face-access-system/issues/105)) ([abc6bac](https://github.com/Piotr-Gajewski/face-access-system/commit/abc6bac6e933d9a89101cdc89ea717f9278b1867))
* keep Dependabot on Python 3.12 and one uv release, add CodeQL for Python ([#101](https://github.com/Piotr-Gajewski/face-access-system/issues/101)) ([39f74c4](https://github.com/Piotr-Gajewski/face-access-system/commit/39f74c4b51f3168ed757de773e2a9214f94b3f65))


### Documentation

* add a sprint issue template and describe sprints ([#84](https://github.com/Piotr-Gajewski/face-access-system/issues/84)) ([46abe07](https://github.com/Piotr-Gajewski/face-access-system/commit/46abe0734663dcabbf9df1f6b42c698382ad04cd))
* keep agents from viewing research data ([#93](https://github.com/Piotr-Gajewski/face-access-system/issues/93)) ([610bbfb](https://github.com/Piotr-Gajewski/face-access-system/commit/610bbfb4efc26bfa814aaf5283401e04e4c6cb3d))
* rewrite the README for readers new to the project ([#89](https://github.com/Piotr-Gajewski/face-access-system/issues/89)) ([b3cca83](https://github.com/Piotr-Gajewski/face-access-system/commit/b3cca839dbb65a6fe082f5141080348eef5d2413))
* show the first result on the front page and add experiment instructions for agents ([#118](https://github.com/Piotr-Gajewski/face-access-system/issues/118)) ([03bc176](https://github.com/Piotr-Gajewski/face-access-system/commit/03bc1763540f6e2dceea99fba96210f3d1aad593))
* use the research design's metric names in READMEs ([#88](https://github.com/Piotr-Gajewski/face-access-system/issues/88)) ([345e3ff](https://github.com/Piotr-Gajewski/face-access-system/commit/345e3ff7b1330fe89cefb450fa5f654179d26c02))


### Build

* bump the python group with 2 updates ([#108](https://github.com/Piotr-Gajewski/face-access-system/issues/108)) ([e4d0a09](https://github.com/Piotr-Gajewski/face-access-system/commit/e4d0a0997ee489e0ef08649881e6e313a3e535a1))


### Continuous Integration

* **ai-review:** read the whole change, list lock changes and review with Opus on request ([#115](https://github.com/Piotr-Gajewski/face-access-system/issues/115)) ([07db9b1](https://github.com/Piotr-Gajewski/face-access-system/commit/07db9b1bf364d8cdd6fcee912918ab011f2c5b0e))
* bump anthropics/claude-code-action from 1.0.292 to 1.0.295 in the github-actions group across 1 directory ([#102](https://github.com/Piotr-Gajewski/face-access-system/issues/102)) ([f9ff46a](https://github.com/Piotr-Gajewski/face-access-system/commit/f9ff46a8d96154337c66b11624b306de8cb1212d))
* bump anthropics/claude-code-action from 1.0.295 to 1.0.296 in the github-actions group across 1 directory ([#106](https://github.com/Piotr-Gajewski/face-access-system/issues/106)) ([12a4979](https://github.com/Piotr-Gajewski/face-access-system/commit/12a49790f12f1b2c8106a9c7003d35d6d1e36d0a))


### Chores

* bump https://github.com/astral-sh/uv-pre-commit from 0.13.12 to 0.13.13 in the uv group ([#111](https://github.com/Piotr-Gajewski/face-access-system/issues/111)) ([f3af8f8](https://github.com/Piotr-Gajewski/face-access-system/commit/f3af8f8bb147eb0f588f586c5d53ee9c7936edc1))
* bump https://github.com/hadolint/hadolint from v2.15.1 to 2.16.1 in the pre-commit group ([#112](https://github.com/Piotr-Gajewski/face-access-system/issues/112)) ([afc800c](https://github.com/Piotr-Gajewski/face-access-system/commit/afc800ca5ba139626730d7bb8e85c38246827ce2))

## [0.1.1](https://github.com/Piotr-Gajewski/face-access-system/compare/v0.1.0...v0.1.1) (2026-12-09)


### Continuous Integration

* add an advisory AI review of pull requests ([#81](https://github.com/Piotr-Gajewski/face-access-system/issues/81)) ([0aca6b6](https://github.com/Piotr-Gajewski/face-access-system/commit/0aca6b6db7d88b037822677453a7053d564dd1e8))
* add SonarQube Cloud analysis and block merging on CodeQL alerts ([#79](https://github.com/Piotr-Gajewski/face-access-system/issues/79)) ([323d3ba](https://github.com/Piotr-Gajewski/face-access-system/commit/323d3ba72b5cf1ee7776c4fc011a09237aae01e0))

## 0.1.0 (2026-12-08)


### Documentation

* add AGENTS.md, CLAUDE.md and CONTRIBUTING.md ([#60](https://github.com/Piotr-Gajewski/face-access-system/issues/60)) ([25d2117](https://github.com/Piotr-Gajewski/face-access-system/commit/25d211757a2afe594295b0b9805fe4a945872895))
* describe the files the release pull request changes ([#78](https://github.com/Piotr-Gajewski/face-access-system/issues/78)) ([839c20d](https://github.com/Piotr-Gajewski/face-access-system/commit/839c20d072c3c71d7732ada2e28558332b760940))


### Continuous Integration

* add base CI workflow with SHA-pinned actions and Dependabot ([#71](https://github.com/Piotr-Gajewski/face-access-system/issues/71)) ([08917d6](https://github.com/Piotr-Gajewski/face-access-system/commit/08917d6e68127d0ed6527dec6071f48910e0e7e8))
* check pull request titles and prepare releases with release-please ([#74](https://github.com/Piotr-Gajewski/face-access-system/issues/74)) ([5d6fc84](https://github.com/Piotr-Gajewski/face-access-system/commit/5d6fc844c322a2471aa6b4038b949ae543a084c8))
* enable CodeQL default setup through the setup script ([#73](https://github.com/Piotr-Gajewski/face-access-system/issues/73)) ([bd81274](https://github.com/Piotr-Gajewski/face-access-system/commit/bd81274bc9767536f10f14ee0caa6bf64f1320ee))


### Chores

* add GitHub setup script ([#64](https://github.com/Piotr-Gajewski/face-access-system/issues/64)) ([c4fd5f6](https://github.com/Piotr-Gajewski/face-access-system/commit/c4fd5f6f1aa169ea9ea00cf63de7a117c95af68b))
* add issue and pull request templates ([#4](https://github.com/Piotr-Gajewski/face-access-system/issues/4)) ([c025501](https://github.com/Piotr-Gajewski/face-access-system/commit/c025501bb90629285e0674c32ffebef24b90495d))
* add monorepo skeleton with component READMEs ([#65](https://github.com/Piotr-Gajewski/face-access-system/issues/65)) ([4d7b3c8](https://github.com/Piotr-Gajewski/face-access-system/commit/4d7b3c83c48aaad68867f3acfca8df0cd889a6a8))
* add pre-commit guards for embeddings, models and notebooks ([#70](https://github.com/Piotr-Gajewski/face-access-system/issues/70)) ([324faaf](https://github.com/Piotr-Gajewski/face-access-system/commit/324faafbd6b73a1ba5234609a7ab16ebe2743739))
* add pre-commit hooks ([#66](https://github.com/Piotr-Gajewski/face-access-system/issues/66)) ([a154e64](https://github.com/Piotr-Gajewski/face-access-system/commit/a154e6489113d38d46d807006e8aefcc566e967c))
* add start-ticket skill ([#62](https://github.com/Piotr-Gajewski/face-access-system/issues/62)) ([22e06db](https://github.com/Piotr-Gajewski/face-access-system/commit/22e06db59e66f7b9c9b0c839ccdd23bfc9ec9a01))
* repositiry first setup ([cde67e0](https://github.com/Piotr-Gajewski/face-access-system/commit/cde67e073da9c1a23a36ea75880b04224462fca2))
