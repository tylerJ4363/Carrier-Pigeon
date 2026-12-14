"""On-demand simulated key supply and its advertised limits."""
limits = dict(key_size=256, max_key_count=100000, max_key_per_request=128,
              min_key_size=32, max_key_size=1024, max_SAE_ID_count=0)


def status():
    return dict(source_KME_ID="alice-kme", target_KME_ID="bob-kme",
                master_SAE_ID="alice", slave_SAE_ID="bob",
                stored_key_count=0, **limits)
