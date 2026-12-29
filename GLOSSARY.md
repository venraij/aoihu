# Sensus IHU modding

Working vocabulary for the Volvo Sensus (SPA) IHU reverse-engineering and
modding workspace.

## Language

**IHU**:
The infotainment head unit — the Volvo control unit this workspace modifies.
_Avoid_: "infotainment computer".

**VCM (Vehicle Connectivity Module):**
The Volvo in-car connectivity module mediating cloud services to the **IHU**
(WiFi enable/connect, Remote Update Service). Distinct from the **IHU** itself.
_Avoid_: "VCM" for the IHU's WiFi radio alone.

**Sensus (WinCE, SPA)**:
Volvo's infotainment platform on SPA-architecture vehicles; the reference unit
runs WinCE 7. Distinct from P3 "Sensus Connect" and from Android-Automotive
Sensus (MY2022–23+). "Sensus 2.0" names the May 2017 dealer software update
(UI refresh), not the platform.
_Avoid_: "Sensus 2.0" for the platform; "Sensus Connect" for SPA units.

**Stock**:
The unmodified factory state of the **IHU** — software, configuration, and
behaviour — the baseline **modding** preserves.
_Avoid_: factory, OEM, original.

**Modding**:
Changing the **IHU**'s software or content, within the scope boundary: any
change whose write target is not the flash-resident OS image.
_Avoid_: hacking, jailbreaking, rooting.

**Development platform**:
The workspace goal — the tooling, environment, and knowledge base that make
**modding** the **IHU** easier. The workspace is living; the platform grows
continuously and has no final "done" state.
_Avoid_: "the SDK" (one input), "the toolchain" (one pillar).

**Example project**:
A concrete build demonstrating what the **development platform** can produce;
full-screen CarPlay is the canonical example.
_Avoid_: demo, proof of concept.

**Track G**:
The workstream for reaching the **IHU** in place, without removing it.
_Avoid_: extraction track.

**Flash modification**:
The out-of-scope boundary for **modding**: rewriting the flash-resident OS
image (SBL-level flashes, OS re-flash). The boundary is the target of the
write, not the container format.
_Avoid_: "flashing" alone (ambiguous).

**Vendored**:
Third-party content carried inside this repo's tracked tree — code, prose,
data-as-expressed, documents, or media. Done only when the source license
permits carrying; the upstream license and copyright travel with it, and the
source is credited.
_Avoid_: "copied", "imported".

**Cited**:
A third-party source referenced by link or inline citation, without carrying
its content. The default for expression whose license does not permit carrying
(non-commercial, unlicensed, or vendor content).
_Avoid_: "quoted" (implies a verbatim carry).

**sensus-sdk**:
sls13n's reverse-engineered Sensus Qt app runtime and example apps — what an
app's view executable is built against. The **OpenIHU SDK** builds on it but
does not contain it.
_Avoid_: "the SDK" (ambiguous); "moved into OpenIHU".

**OpenIHU SDK**:
The OpenIHU community's app toolchain and conventions — package IDs, manifest
format, app packaging, and a native-app route. Builds on **sensus-sdk**;
neither replaces nor contains it.
_Avoid_: "sensus-sdk" for this project.

**PowerVR Rogue**:
The IMG GPU family (Series6) in the **IHU** — the `ddi_rgx.dll`/`DRV_RGX.LOG`
log names prove the family; the G6400 model is assumed from the
community-sourced R-Car H2 SoC claim.
_Avoid_: "SGX" (the previous generation; the log names say Rogue).

**glremote**:
The bench's guest-side EGL/GLES client driver shipped as `libEGL.dll`/
`libGLESv2.dll`; it sends OpenGL ES calls over shared VM RAM to **glhost**.
_Avoid_: "the GL driver" (ambiguous with the real unit's driver).

**glhost**:
The Linux host process that executes the glremote command stream on the
host's GL stack; carries the **Rogue profile**.
_Avoid_: "the GPU emulator" (it is the host executor; the profile emulates).

**softgl**:
The bench's in-guest software renderer that pattern-matches Qt's built-in
shaders; needs no glhost but only knows those shaders.
_Avoid_: "the software driver" (ambiguous).

**Rogue profile**:
glhost's PowerVR-faithful mode — precision and caps served as the chip would
serve them, deterministic software rendering — selected via the bench's GPU
option.
_Avoid_: "the emulator" alone (the profile is the emulation, glhost is the
host).
