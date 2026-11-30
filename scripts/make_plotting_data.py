from pathlib import Path
import json

import pandas as pd
import numpy as np
import probeinterface as pi
import spikeinterface.full as si
import argparse

def parse_args():
    parser = argparse.ArgumentParser(
        description="Run spike sorting with specified probe and sorter."
    )
    parser.add_argument(
        "--probe",
        type=str,
        default="ProbeA",
    )
    parser.add_argument(
        "--sorter_name",
        type=str,
        default="lupin",
    )
    return parser.parse_args()

def main():

    args = parse_args()

    sorter_name = args.sorter_name

    si.set_global_job_kwargs(n_jobs=1)

    probe_name = f'abcEphys03_{args.probe}'

    print(f"{probe_name=}")

    with open(f'config_{probe_name}.json') as f:
        config = json.load(f)
    experiment_path = Path(config['experiment_path'])
    chunks = config['chunks']
    probe_path = config['probe_path']
    chunk_filepaths = [experiment_path / chunk for chunk in chunks]
    processed_folder = Path("processed/abcEphys03/")

    probe = pi.read_probeinterface(experiment_path / probe_path)

    clumps = pd.read_csv(f'M43_{args.probe}_clumps.csv')

    print(f"{clumps['clump'].values=}")

    from aeon.dj_pipeline.utils.spike_sorting_utils import read_bonsai_onix_arrow
        
    for chunk_filepath in chunk_filepaths:

        rec = si.unsigned_to_signed(
            read_bonsai_onix_arrow(
                str(chunk_filepath),
                sampling_frequency=30_000,
                gain_to_uV=3.05176,
                offset_to_uV=0,
            )
        )

        rec.set_probegroup(probe)


        rec.set_property(key='clump', values=clumps['clump'].values)
        split_property = 'clump'
        shank_ids = np.sort(np.unique(clumps['clump'].values))
        shank_ids = [shank_id for shank_id in shank_ids if not (shank_id == -1.0)]

        print(shank_ids)
        print(rec.get_property('clump'))

        for shank_id in shank_ids:
            grouped_rec = rec.split_by(split_property)[shank_id]
            
            sorter_output_folder = processed_folder / (
                chunk_filepath.name.split(".")[0] + f"_{sorter_name}_sorter_output_{probe_name}_s{int(shank_id)}"
            )
            analyzer_output_folder = processed_folder / (
                chunk_filepath.name.split(".")[0] + f"_{sorter_name}_analyzer_{probe_name}_s{int(shank_id)}"
            )

            if Path(str(analyzer_output_folder) + ".zarr").is_dir():
                print("skipping ...")
                continue
            else:
                print(f"processing {analyzer_output_folder}...")
            
            sort = si.run_sorter(
                sorter_name,
                grouped_rec,
                folder=sorter_output_folder,
                apply_motion_correction=False,
                #do_motion_estimation=True,
                verbose=True,
                remove_existing_folder=True,
                detect_threshold=7.0,
                with_output=True,
            )
            
            analyzer = si.create_sorting_analyzer(
                sort,
                si.bandpass_filter(si.common_reference(grouped_rec)),
                folder=analyzer_output_folder,
                overwrite=True,
                format="zarr",
            )
            
            analyzer.compute(
                [
                "random_spikes",
                "noise_levels",
                "templates",
                "unit_locations",
                "spike_locations",
                "spike_amplitudes",
                "quality_metrics",
                "template_metrics",
                "correlograms",
                ]
            )
            
            unit_quality = si.bombcell_label_units(analyzer)
            analyzer.set_sorting_property(
                key="bombcell", values=np.array(unit_quality["bombcell_label"], dtype=str)
            )

if __name__ == "__main__":
    main()
