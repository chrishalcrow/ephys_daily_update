from aeon.dj_pipeline import acquisition
from aeon.dj_pipeline.utils.ephys_utils import read_amplifier_recording
from aeon.dj_pipeline.ephys import EphysChunk
from pathlib import Path
import spikeinterface.full as si
import numpy as np
import probeinterface as pi
import pandas as pd

si.set_global_job_kwargs(n_jobs=8)

experiment_name = 'abcEphys03-aeon3'
clump_paths = ['M43_ProbeA_clumps.csv', 'M43_ProbeB_clumps.csv']

probe_paths = ['/ceph/aeon/aeon/data/raw/AEONX1/abcEphys03/2026-11-17T094259Z/NeuropixelsV2/M43_ProbeA_mPFC_v1.json', '/ceph/aeon/aeon/data/raw/AEONX1/abcEphys03/2026-11-17T094259Z/NeuropixelsV2/M43_ProbeB_HPC_v1.json']


def get_clump_recording(chunks, experiment_name, clump_id, probe_path, clump_path):

    raw_dirs = [Path(acquisition.Experiment.get_data_directory({'experiment_name': experiment_name}, directory_type=chunk['directory_type'])) for chunk in chunks]

    si_recs = [
        read_amplifier_recording(raw_dir / chunk['file_path'], num_channels=384, fs_hz=30_000, num_samples=chunk['ephys_num_samples'], gain_to_uV=3.05176, offset_to_uV=0)
        for raw_dir, chunk in zip(raw_dirs, chunks)
    ]
    si_recording = si.concatenate_recordings(si_recs)

    probe = pi.read_probeinterface(probe_path).probes[0]
    si_recording.set_probe(probe)

    clumps = np.nan_to_num(pd.read_csv(clump_path)['clump'].values, nan=-1)
    si_recording.set_property('clump', clumps)

    pp_rec = si.common_reference(si.bandpass_filter(si.unsigned_to_signed(si_recording)))

    return pp_rec.split_by('clump')[clump_id]


def get_sliced_rec(rec, interval_to_compute_on, jump_between_intervals):
    total_samples = rec.get_num_samples()
    a=0
    frame_slices = []
    while True:
        interval = [
            0 + a*jump_between_intervals,
            interval_to_compute_on + a*jump_between_intervals
        ]
        if interval[1] < total_samples:
            frame_slices.append(interval)
            a += 1
        else:
            break
    rec_slices = [rec.frame_slice(start_frame = frame_slice[0], end_frame= frame_slice[1]) for frame_slice in frame_slices]
    sliced_rec = si.concatenate_recordings(rec_slices)
    return sliced_rec

for probe_index, (probe_path, clump_path) in enumerate(zip(probe_paths, clump_paths)):

    insertion_number = probe_index + 1
    chunks = ((EphysChunk * EphysChunk.File) & {'experiment_name': experiment_name, 'insertion_number': insertion_number}).to_dicts(order_by = 'chunk_start')

    probe_name = 'ProbeA' if 'ProbeA' in probe_path else 'ProbeB'

    clump_ids = np.unique(np.nan_to_num(pd.read_csv(clump_path)['clump'].values, nan=-1))

    for clump_id in clump_ids:
        if clump_id == -1:
            continue
        print(f"doing clump {clump_id} for probe {probe_name}")

        interval_to_compute_on = 30_000*10

        # files are named {first_chunk_start}_{last_chunk_start}.npz; only compute chunks after the latest saved one
        peaks_dir = Path(f'peaks/{probe_name}_clump{int(clump_id)}')
        peaks_dir.mkdir(parents=True, exist_ok=True)
        last_done = max((p.stem.split('_')[1] for p in peaks_dir.glob('*.npz')), default='')
        new_chunks = [
            c for c in chunks
            if f"{c['chunk_start']:%Y-%m-%dT%H-%M-%S}" > last_done and c['ephys_num_samples'] >= interval_to_compute_on
        ]
        if len(new_chunks) == 0:
            continue

        rec = get_clump_recording(new_chunks, experiment_name, clump_id, probe_path, clump_path)

        # first 10s of each chunk; peak i belongs to chunk_starts[peaks['sample_index'][i] // interval_to_compute_on]
        chunk_offsets = np.cumsum([0] + [c['ephys_num_samples'] for c in new_chunks[:-1]])
        pp_rec = si.concatenate_recordings([rec.frame_slice(start_frame=s, end_frame=s + interval_to_compute_on) for s in chunk_offsets])

        chunk_starts = [f"{c['chunk_start']:%Y-%m-%dT%H-%M-%S}" for c in new_chunks]

        peaks_path = peaks_dir / f"{chunk_starts[0]}_{chunk_starts[-1]}.npz"

        # we only need the peaks, so don't fail if motion estimation does
        _, motion_info = si.compute_motion(pp_rec, output_motion_info=True, raise_error=False, folder=peaks_path)

