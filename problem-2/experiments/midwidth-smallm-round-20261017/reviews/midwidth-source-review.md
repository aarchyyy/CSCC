# Small-M independent follow-up

All kernel bodies remain byte-identical to d429; only host M<=512 and N/alignment branch added. This conservative size restriction leaves larger M on d429 after the R3 N320 M1025 sustained15.6% regression. It is a shape heuristic, not a measured hardware occupancy proof. Old66 all exposed; new seeds only after source/ELF/protocol freeze.
