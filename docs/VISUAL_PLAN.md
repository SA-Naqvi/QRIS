# Q-RIS visual plan

Three pages, three jobs. They share data and a few drawing components but not a layout.

| Page | Route | Job | Feel |
|---|---|---|---|
| Landing | `#/` | Make a stranger understand the idea in 40 seconds of scrolling | Cinematic, one scene that changes as you scroll |
| Showcase | `#/showcase` | Evidence: setup, formulation, comparison, limits | Editorial, sticky explanation column beside figures |
| Demo | `#/demo` | Let a judge press Run and watch it work | Workbench: one screen, controls left, live panels right |

Palette is fixed: forest `#013328`, bone `#E3DCD2`, copper `#CC8B65`, soot `#100C0D`.
Copper always means "chosen / active / optimal". Bone means valid. Outlines mean "breaks a rule" or "not chosen".

## The one visual idea

The RIS surface drawn as 128 tiles (16 x 8), each coloured by phase. When the active pattern changes, tiles
re-colour from the centre outward. This is the physical act the scheduler pays a slot for, so it appears on every page:
hero, scroll scene, schedule view, demo stage.

## Landing

1. **Hero.** Headline from real numbers ("One surface. 3 users. 2 slots."), the live tile surface cycling through the slots of the exact optimum, two buttons (Demo, Showcase).
2. **Scroll scene** (CSS sticky stage inside an 85vh-per-step track (~425vh total), GSAP ScrollTrigger drives the step):
   - step 0, one pattern for everyone: surface shows the all-users pattern, map has every beam on, meter reads the repo energy;
   - step 1, the cliff: surface switches to the first slot's pattern, text names the user who would now need X dBm (over the cap);
   - steps 2..n, one per slot: tiles re-colour, beams reach only that slot's users, meter climbs by that slot's energy;
   - last step, the total against the baseline with a counting number.
   Text is generated from the API data, so it stays true for either instance.
3. **Pipeline.** Five stages joined by a path that draws itself on scroll: channels, codebook, qubits, QAOA circuit, schedule. Each stage has a small real picture (users on the map, a pattern, a coefficient grid, circuit columns, a mini timeline).
4. **Numbers.** Four figures counted up on entry: energy saved, qubits, exact solvers that agree, valid-shot lift over chance.
5. **Close.** Two large links.

Motion budget: tile re-colouring (the signature), the scroll scene, the pipeline path. Nothing else animates on its own.

## Showcase

Reuses the editorial sections: setup (map, power matrix, codebook), formulation (variables, cost, proof, matrix),
comparison (methods, ladder, QAOA vs random, mu trade-off, noise), limits. Cached results only, no live run.
A short header states the three claims and links to the Demo.

## Demo (workbench)

```
+ nav --------------------------------------------------------------+
| controls  | surface + map          | schedule (timeline + SNR)    |
| instance  |                        |                              |
| mu        +------------------------+------------------------------+
| p, CVaR   | training curve         | sample histogram             |
| seed      +------------------------+------------------------------+
| [Run]     | circuit                | methods energy | explanation |
+-----------+------------------------+------------------------------+
```
- Sources for the stage: exact optimum, QAOA result, greedy, best single pattern, repo today.
- Run streams the training curve over SSE, then fills the histogram, switches the stage to the QAOA schedule and runs the independent SNR check.
- Explain panel uses LM Studio (`http://localhost:1234/v1`), model picker from the server, template text when it is not running.
- Dense panels with a title bar, 1px outlines, monospace for data. Soot ground so it reads as an instrument, not a page.

## Build order

1. Router (hash), shared data hook, scroll start/stop per page.
2. Extract charts (convergence, histogram, circuit) into `charts.tsx`; run hook `useQaoa`.
3. Demo, then Landing scene, then Landing pipeline and numbers, then Showcase shell.
4. Review each page in a browser at desktop and phone width; fix overflow, contrast, clipped labels.
5. Demo rehearsal: cold load, Run on 13 qubits, Explain, switch instance, reduced-motion check.
