"""Opt-in portrait timeline and review format; legacy plans stay unchanged."""
VERTICAL = 'vertical-30'
VERTICAL_PRESETS = {'vertical-preview': (270, 480, 6), 'vertical-1080p': (1080, 1920, 32)}


def validate_format(plan):
    fmt = plan.get('format')
    fps = plan['fps']
    if fmt == VERTICAL:
        if type(fps) is not int or fps != 30:
            raise ValueError('Vertical production requires 30 fps')
    elif fmt is not None or fps not in (12, 24):
        raise ValueError('Expected legacy 12/24 fps or explicit vertical-30 at 30 fps')


def check_mode(plan, mode):
    validate_format(plan)
    if (plan.get('format') == VERTICAL) != (mode in VERTICAL_PRESETS):
        raise ValueError('Review and render must use the same production aspect')


def check_panels(folder, plan, mode):
    check_mode(plan, mode)
    if plan.get('format') != VERTICAL:
        return
    from PIL import Image
    for shot in plan['shots']:
        with Image.open(folder / (shot['id'] + '.png')) as im:
            w, h = im.size
            if w * 16 != h * 9:
                raise ValueError('Review panel is not 9:16: ' + shot['id'])
            im.verify()
