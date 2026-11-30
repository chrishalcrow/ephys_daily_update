import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import spikeinterface.full as si

probe_names = ['abcEphys02_ProbeA', 'abcEphys02_ProbeB']
probe_names = ['abcEphys03_ProbeA', 'abcEphys03_ProbeB']

for probe_name in probe_names:

    with open(f'config_{probe_name}.json') as f:
        config = json.load(f)

    y_lims = config['y_lims']
    experiment_path = Path(config['experiment_path'])
    chunks = config['chunks']
    probe_path = config['probe_path']

    chunk_filepaths = [experiment_path / chunk for chunk in chunks]

    processed_folder = Path("processed/abcEphys03/")

    num_files = len(chunk_filepaths)

    if 'ProbeB' in probe_name:
        shank_ids = [0,1,2,3,4,5,6,7,8,9,10]
    else:
        shank_ids = [0,1,2,3,4]

    unit_fig, unit_axs = plt.subplots(ncols=num_files, nrows=len(shank_ids), figsize=(3 + num_files, 10))
    fr_fig, fr_axs = plt.subplots(ncols=num_files, nrows=len(shank_ids), figsize=(3 + num_files, 10))
    amp_fig, amp_axs = plt.subplots(
        ncols=num_files, nrows=len(shank_ids), figsize=(3 + 2 * num_files, 10)
    )

    for chunk_id, chunk_filepath in enumerate(chunk_filepaths):
        for shank_id in shank_ids:
            unit_ax = unit_axs[shank_id][chunk_id]
            fr_ax = fr_axs[shank_id][chunk_id]            
            amp_ax = amp_axs[shank_id][chunk_id]

            analyzer_output_folder = processed_folder / (
                chunk_filepath.name.split(".")[0] + f"_lupin_analyzer_{probe_name}_s{int(shank_id)}.zarr"
            )

            if not analyzer_output_folder.is_dir():
                continue

            analyzer = si.load_sorting_analyzer(analyzer_output_folder, load_extensions=False)
            analyzer._recording = None
            quality_metrics = analyzer.get_extension("quality_metrics")
            
            if quality_metrics is None:
                print(f"skipping {analyzer_output_folder} as no qms")
                continue

            firing_rates = quality_metrics.get_data()['firing_rate'].values
            snrs = analyzer.get_extension("quality_metrics").get_data()['snr'].values

            si.plot_drift_raster_map(
                sorting_analyzer=analyzer, ax=amp_ax, scatter_decimate=10, clim=(-220.0,30.0), cmap='spring',
            )
            amp_ax.set_ylim(y_lims[shank_id][0], y_lims[shank_id][1])

            bombcell_labels = analyzer.get_sorting_property("bombcell")
            unit_locations = analyzer.get_extension("unit_locations").get_data()
            data = np.array([bombcell_labels, unit_locations[:, 0], unit_locations[:, 1], firing_rates, snrs])

            location_info = pd.DataFrame(data.T, columns=["quality", "x_loc", "y_loc", "firing_rate", "snr"])

            mua = location_info.query('quality == "mua"')
            good = location_info.query('quality == "good"')

            fr_ax.scatter(
                np.log(np.array(location_info["firing_rate"].values, dtype=float)),
                np.array(location_info["y_loc"].values, dtype=float),
                s=np.array(location_info["snr"].values, dtype=float)*5,
                alpha=0.6,
                edgecolors="k",
                linewidths=0.5,
            )

            unit_ax.scatter(
                np.array(mua["x_loc"].values, dtype=float),
                np.array(mua["y_loc"].values, dtype=float),
                c="darkorange",
                alpha=0.45,
                s=25,
                edgecolors="none",
                label=f"MUA (n={len(mua)})",
                zorder=2,
            )

            unit_ax.scatter(
                np.array(good["x_loc"].values, dtype=float),
                np.array(good["y_loc"].values, dtype=float),
                c="#00C853",
                alpha=0.95,
                s=55,
                edgecolors="#004D20",
                linewidths=1.5,
                label=f"Good (n={len(good)})",
                zorder=3,
            )

            xmin, xmax = unit_ax.get_xlim()
            xmin -= 100
            xmax += 100
            unit_ax.set_xlim(xmin, xmax)

            unit_ax.set_ylim(y_lims[shank_id][0], y_lims[shank_id][1])
            #unit_ax.set_aspect("equal")
            unit_ax.grid(axis="y")
            
            fr_ax.set_ylim(y_lims[shank_id][0], y_lims[shank_id][1])
            fr_ax.grid(axis="y")
            fr_ax.set_xlim(-2.5,5)            

            amp_ax.set_title("")
            
            if shank_id == 0:
                day_title = f"{chunk_filepath.parts[-3] + ', ' + chunk_filepath.name.split('_')[-1].split('.')[0]}"
                unit_ax.set_title(day_title, fontsize=6)
                amp_ax.set_title(day_title, fontsize=6)
                fr_ax.set_title(day_title, fontsize=6)

            if chunk_id == 0:
                shank_text = f"Clump {shank_id}"
                unit_ax.set_ylabel(shank_text)
                amp_ax.set_ylabel(shank_text)
                fr_ax.set_ylabel(shank_text)

            if chunk_id > 0:
                unit_ax.tick_params(
                    axis="both",
                    which="both",
                    bottom=False,
                    top=False,
                    left=False,
                    right=False,
                    labelbottom=False,
                    labelleft=False,
                )
                fr_ax.tick_params(
                    axis="both",
                    which="both",
                    bottom=False,
                    top=False,
                    left=False,
                    right=False,
                    labelbottom=False,
                    labelleft=False,
                )

 
                amp_ax.tick_params(
                    axis="both",
                    which="both",
                    labelbottom=False,
                    labelleft=False,
                )

                amp_ax.set_xlabel("")
                amp_ax.set_ylabel("")

            for spine in unit_ax.spines.values():
                spine.set_visible(False)

    amp_fig.tight_layout()
    amp_fig.savefig(f"plots/{probe_name}_spike_rasters.png")

    unit_fig.tight_layout()
    unit_fig.savefig(f"plots/{probe_name}_unit_quality.png")
    
    fr_fig.tight_layout()
    fr_fig.savefig(f"plots/{probe_name}_firing_rate.png")
