"""Byte-verified playback of completed V3 shot artifacts without scene evaluation."""
from time import perf_counter
from studio.accelerator_v3 import clip_key, frame_key, layout


def replay_artifacts(cache, report, encoder, verify_inputs):
    """Trusted V3 receipt only. Missing/corrupt artifacts stop; never render or encode."""
    begin = perf_counter()
    if report.get('state') != 'full_quality_review_candidate' or report.get('delivery_approved') is not False:
        raise ValueError('Completed V3 candidate receipt required')
    job = report['job']; identity = report['identity']; expected = layout(identity['plan'])
    from studio.accelerator_v3 import digest
    if job != digest(identity) or len(report['shots']) != len(expected): raise ValueError('Invalid V3 receipt identity')
    records = []; frames = 0
    with cache.lock(job):
        if (cache.root/(job+'.invalid')).exists(): raise ValueError('V3 job invalidated')
        verify_inputs(identity)
        for (name, start, count), shot in zip(expected, report['shots']):
            if (shot['shot'], shot['start'], shot['count']) != (name, start, count) or len(shot['frames']) != count:
                raise ValueError('Receipt timeline mismatch')
            inputs = []
            for i in range(count):
                entry = cache.read(frame_key(job,name,start+i),'frame.png')
                if entry is None or entry[1]['details'] != shot['frames'][i]: raise ValueError('Missing or changed frame; use V3 resume')
                inputs.append(entry[1])
            key = clip_key(encoder,identity['plan']['fps'],inputs)
            if key != shot['clip_key']: raise ValueError('Encoder identity or frame sequence changed')
            entry = cache.read(key,'clip.mp4')
            if entry is None or entry[1]['sha256'] != shot['clip_sha256']: raise ValueError('Missing or changed clip; use V3 resume')
            records.append({**shot,'clip':str(entry[0])}); frames += count
        verify_inputs(identity)
    return {'state':'verified_cached_review_replay','job':job,'shots':records,'frame_cache_hits':frames,
            'clip_cache_hits':len(records),'render_calls':0,'encode_calls':0,'stage_loads':0,
            'total_seconds':perf_counter()-begin,'paid_api_calls':0,'delivery_approved':False}
