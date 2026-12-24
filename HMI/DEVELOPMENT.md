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

## US landscape

The US landscape version is built from the EU one, so do not edit `HMI/HMI-US/landscape/nspanel_US_L` by hand. After a change in `HMI/HMI-EU`, run:

```
python3 HMI/build_us_landscape.py
```

On the main and devel branches, a GitHub workflow does this too ([TFT files](#project-and-tft-files)).

The script needs Python 3.11 or later. It shifts every page 15 pixels to the right, reports the model `us-l`, turns `lcd_dev` off, and removes the screensavers' strip that asks to change the model.

## Project and TFT files

Built `.HMI` files are ignored by git. If you change one in the Nextion Editor, bring the change back into the source folder, as the next build replaces the file.

After each change to an HMI project on the main or devel branch, a GitHub workflow compiles the TFT files of all three panels, and commits them. To compile one yourself, compile the built `.HMI` file in the Nextion Editor, or use `nxwright compile HMI/HMI-EU HMI/nspanel.tft --overwrite`. nxwright compiles with the firmware of Nextion Editor 1.68.2. Test the result on a panel before you release it.
