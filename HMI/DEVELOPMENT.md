# HMI development

The HMI projects are kept as [nxwright](https://github.com/nixiewright/nxwright) source folders, not as `.HMI` files:

| Panel | Source folder | TFT file |
| --- | --- | --- |
| EU | `HMI/HMI-EU` | `HMI/nspanel.tft` |
| US portrait | `HMI/HMI-US/portrait/nspanel_US_P` | `HMI/HMI-US/portrait/nspanel_US_P.tft` |
| US landscape (generated) | `HMI/HMI-US/landscape/nspanel_US_L` | `HMI/HMI-US/landscape/nspanel_US_L.tft` |

This repository's devcontainer has nxwright and its VS Code extension installed. To work without it, install nxwright as its README describes. Then edit the files in the source folders, and run from the root of this repository:

```
nxwright check HMI/HMI-EU                                    # find errors
nxwright build HMI/HMI-EU HMI/nspanel.HMI                    # build a project file for the Nextion Editor
nxwright diff HMI/HMI-EU HMI/HMI-US/portrait/nspanel_US_P        # compare the EU and US versions
```

## Shared code

The code is written in nxlang, nxwright's own syntax. All panels use the same code, in `HMI/shared`:

| Path | Contents |
| --- | --- |
| `lib/serial.nx` | `receiveCommand()` and `sendCommand()`: the serial protocol |
| `lib/commands.nx` | The commands that every page handles, such as `time`, `dimmode`, and `pageType` |
| `lib/card.nx`, `lib/popup.nx`, `lib/screensaver.nx` | What all cards, all popups, and all screensavers do |
| `lib/light.nx`, `lib/mode_list.nx` | What the two light popups, and the thermostat and fan popups, have in common |
| `lib/rows`, `lib/tiles` | The rows of `cardEntities`, and the tiles of the grid cards |
| `pages` | The code of each page |

A source folder has its own page layouts (`pages/*.page.toml`), fonts, and pictures. Its `pages/*.nx` files include the shared code, and hold only what differs between the panels, such as the number of rows. `pageTest` is the only page with separate code. For example, a change of `cardMedia` goes into `HMI/shared/pages/cardMedia.nx`, and reaches all panels. Then check all of them:

```
python3 HMI/build_us_landscape.py
nxwright check HMI/HMI-EU
nxwright check HMI/HMI-US/portrait/nspanel_US_P
nxwright check HMI/HMI-US/landscape/nspanel_US_L
```

Keep in mind:

- nxwright only includes files from inside a source folder, so each one has a symbolic link `shared` to `HMI/shared`. On Windows, git creates it only with Developer Mode on, and after `git config core.symlinks true`. Otherwise use the devcontainer, or WSL.
- A page has 3,584 bytes of memory, which `nxwright check` verifies. `popupThermo`, `popupInSel`, and the portrait `cardEntities` are almost full. Global variables count on every page. So does each level of functions that call functions, with 4 bytes. Functions with parameters, and texts that join numbers, cost more.
- `receiveCommand()` and `sendCommand()` change `sys0`, and `receiveCommand()` also `sys1`.
- The pages use their components by name, so a component that the shared code uses needs the same name on every panel. The same goes for fonts and pictures.

## US landscape

The US landscape version is built from the EU one, so do not edit `HMI/HMI-US/landscape/nspanel_US_L` by hand. After a change in `HMI/HMI-EU` or `HMI/shared`, run:

```
python3 HMI/build_us_landscape.py
```

On the main and devel branches, a GitHub workflow does this too ([TFT files](#project-and-tft-files)).

The script needs Python 3.11 or later. It shifts every page 15 pixels to the right, reports the model `us-l`, turns `lcd_dev` off, and removes the screensavers' strip that asks to change the model.

## Project and TFT files

Built `.HMI` files are ignored by git. If you change one in the Nextion Editor, bring the change back into the source folder, as the next build replaces the file. `nxwright extract` writes the built code, without functions and includes, so copy only the layout from it, and make code changes in `HMI/shared`.

After each change to an HMI project on the main or devel branch, a GitHub workflow compiles the TFT files of all three panels, and commits them. To compile one yourself, compile the built `.HMI` file in the Nextion Editor, or use `nxwright compile HMI/HMI-EU HMI/nspanel.tft --overwrite`. nxwright compiles with the firmware of Nextion Editor 1.68.2. Test the result on a panel before you release it.
