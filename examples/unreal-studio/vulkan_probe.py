"""Draw offscreen with wgpu 0.33.0. No display, engine, credentials or uploads."""

import argparse
import base64
import hashlib
import json
import struct
import zlib

SHADER = """
@vertex fn vertex(@builtin(vertex_index) n: u32) -> @builtin(position) vec4f {
    var p = array<vec2f,3>(vec2f(-0.75,-0.75),vec2f(0.75,-0.75),vec2f(0,0.75));
    return vec4f(p[n],0,1);
}
@fragment fn fragment() -> @location(0) vec4f { return vec4f(1,0.5,0,1); }
"""


def check(raw):
    if len(raw) != 128 * 128 * 4:
        raise ValueError("Unexpected texture size")
    for x, y in [
        (64, 64),
        (64, 24),
        (24, 108),
        (104, 108),
        (8, 8),
        (120, 120),
        (30, 40),
    ]:
        i = 4 * (128 * y + x)
        expected = (255, 128, 0, 255) if (x == 64 or y == 108) else (0, 0, 64, 255)
        if any(abs(a - b) > 1 for a, b in zip(raw[i : i + 4], expected)):
            raise ValueError("Unexpected pixel")


def png(raw):
    def chunk(tag, data):
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data))
        )

    scan = b"".join(b"\0" + raw[i : i + 512] for i in range(0, len(raw), 512))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 128, 128, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(scan))
        + chunk(b"IEND", b"")
    )


def draw(adapter):
    import wgpu

    d = adapter.request_device_sync()
    shader = d.create_shader_module(code=SHADER)
    pipeline = d.create_render_pipeline(
        layout="auto",
        vertex=dict(module=shader, entry_point="vertex"),
        fragment=dict(
            module=shader, entry_point="fragment", targets=[dict(format="rgba8unorm")]
        ),
    )
    texture = d.create_texture(
        size=(128, 128, 1),
        format="rgba8unorm",
        usage=wgpu.TextureUsage.RENDER_ATTACHMENT | wgpu.TextureUsage.COPY_SRC,
    )
    cmd = d.create_command_encoder()
    frame = cmd.begin_render_pass(
        color_attachments=[
            dict(
                view=texture.create_view(),
                clear_value=(0, 0, 0.25, 1),
                load_op="clear",
                store_op="store",
            )
        ]
    )
    frame.set_pipeline(pipeline)
    frame.draw(3)
    frame.end()
    d.queue.submit([cmd.finish()])
    raw = bytes(
        d.queue.read_texture(
            dict(texture=texture), dict(bytes_per_row=512), (128, 128, 1)
        )
    )
    check(raw)
    return png(raw)


def main():
    import wgpu

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--software", action="store_true", help="Require a CPU control")
    args = parser.parse_args()
    for adapter in wgpu.gpu.enumerate_adapters_sync():
        info = adapter.info
        if info["backend_type"] != "Vulkan":
            continue
        if args.software:
            if info["adapter_type"] != "CPU":
                continue
        elif info["vendor_id"] != 0x10DE or info["adapter_type"] != "DiscreteGPU":
            continue
        image = draw(adapter)
        print(
            json.dumps(
                dict(
                    device=info["device"],
                    backend=info["backend_type"],
                    hardware=not args.software,
                    sha256=hashlib.sha256(image).hexdigest(),
                    png=base64.b64encode(image).decode(),
                )
            )
        )
        return
    raise SystemExit("Required Vulkan adapter unavailable")


if __name__ == "__main__":
    main()
