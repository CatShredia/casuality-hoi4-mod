"""Sprite definitions shared by custom focus icon generators."""


def shine(name, texture):
    """Render the two-pass shine used by vanilla focus icons."""
    animations = "".join(
        f'''		animation = {{
			animationmaskfile = "{texture}"
			animationtexturefile = "gfx/interface/goals/shine_overlay.dds"
			animationrotation = {rotation}
			animationlooping = no
			animationtime = 0.75
			animationdelay = 0
			animationblendmode = "add"
			animationtype = "scrolling"
			animationrotationoffset = {{ x = 0.0 y = 0.0 }}
			animationtexturescale = {{ x = 1.0 y = 1.0 }}
		}}
'''
        for rotation in (-90.0, 90.0)
    )
    return (
        f'\tspriteType = {{\n\t\tname = "{name}_shine"\n'
        f'\t\ttexturefile = "{texture}"\n\t\teffectFile = "gfx/FX/buttonstate.lua"\n'
        + animations + "\t}\n"
    )
