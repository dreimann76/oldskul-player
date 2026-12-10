# The artwork, and where it came from

The Skull Relic's picture is the project's own.  This is the record of
where it came from, what was changed, and what may be done with it.

---

## The short version

The original skull and related visual assets were created specifically
for OldSkul through ChatGPT-assisted image generation at the project
owner's direction. Subsequent modifications, including rune
restoration, engraving integration, lighting masks, and appearance
effects, were developed as part of the OldSkul project.

That is the project's account, and the files themselves agree with it:
the three source images carry a signed **C2PA Content Credentials**
record naming the software that made them.

---

## What the files say for themselves

The three original images each carry a `caBX` chunk - the C2PA
"content credentials" box - inside the PNG.  Read, it says:

| | |
|---|---|
| `softwareAgent` | **ChatGPT**, version `gpt-image` |
| `digitalSourceType` | `http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia` |
| `claim_generator_info` | **OpenAI Media Service API** |
| `c2pa.created` | 2026-11-15 |
| `c2pa.converted` | a conversion assertion, also present |
| `c2pa.watermarked.unbound` | present |
| Signature | present, over the manifest and the assertions |

`trainedAlgorithmicMedia` is the IPTC term for a picture made by a
generative model.  The record says the image was made by a generative
model, and names the tool.  It does not say the picture is free of
every possible claim - that is not what a content credential is, and it
is not what this document claims either.

The three images carrying that record are:

```
src/oldskul/skull/assets/skull_relic/source/
    Bronze Rune Skull with Glowing Futhark Jaw.png   the donor
    Heart Mask.png                                   the heart's own drawing
    skull_base_original.png                          the master's artwork
```

### The hashes

So that the artwork can be checked against this record later:

| File | SHA-256 |
|---|---|
| `source/Bronze Rune Skull with Glowing Futhark Jaw.png` | `b6ddb6e025787657c5611f58fffbe73e9b53d420bcdbaec1bec7ea984e6ae6b4` |
| `source/Heart Mask.png` | `3fc7a253e4b93fcab29e18509d4502298a387490fc4eebba2becddd8cb7d6051` |
| `source/skull_base_original.png` | `949ee5ce40570e1188e7faee637ac0016e21331a7df7d270a5e0e55d584a23dc` |
| `source/skull_base_jaw.png` | `ec4c41547c3f09f55ea6cd0cf4e098457a0693d3aec6a5f047699e741478a110` |
| `skull_base.png` (the artwork that ships) | `072b28b09efc9911f8fdbf965be12e3f84f02ea47026aaa66f9897f2288470b9` |
| `oldskul.png` (the application icon) | `af871986fdfffb02c6c88394663fd770102311d121fe45a8bde4190bbe906ded` |
| `oldskul.ico` | `3727860ea2d36e67aae086e3602e5aba9bbd3bd1a29b95a50c1948bfd6d45acf` |

**The shipped skull PNG is frozen.**  It is committed, it is
authoritative, and the build packages it as it stands.  The build
never regenerates it, and this document does not change it.

### Where the record is, and where it is not

The three source images carry the credential.  The **derived** images
do not: the derivation writes the pixels out again, and the credential
does not survive that.  The `source/` copies are kept so that the
record does survive - that is the whole reason they are in the
repository.

`src/oldskul/oldskul.png`, the application icon, carries no credential
either.  It is a copy of the artwork, and the credential was not
carried into it.

---

## What the project did to it

Everything the player draws with the skull was made here.

| | |
|---|---|
| `skull_base_original.png` | the artwork as it was made, with its credential |
| `source/skull_base_jaw.png` | the donor's jaw registered onto the master |
| `skull_base.png` | **the artwork that ships** |
| `masks/` | the eye sockets, the brow and the heart, taken from the artwork's own dark recesses |
| `derived/` | the silhouette and the nasal cavity, found rather than drawn |
| `runes/` | the Elder Futhark, baked as masks rather than taken from a font at run time |
| `heart_bronze.png` | the heart, lit from within |

The scripts that do it are in `scripts/` and are documented in
`docs/skull-relic.md`, `docs/jaw-transplant.md`, `docs/crown-transplant.md`
and `docs/nasal-heart.md`.

---

## The relic skin

`src/oldskul/themes/relic/` - the *skin* around the picture, as
against the picture itself - was written for this project as well: a
theme manifest, a set of small SVG assets and a style reference.  The
assets carry no third-party reference and no content credential; they
are the project's own.

---

## An earlier description, and why it changed

`docs/skins.md` and `README.md` used to say that the relic skin was
"adapted from an external asset kit".  That was a description of how
the work arrived - a skin proposal with its own key names, a nested
`assets/` directory and a style reference, which had to be adapted to
the schema the player already had - and not a statement about where
the artwork came from.  It read as though a third-party kit had been
bought and used, and that was wrong.

The wording has been corrected, and this document is the record of the
truth.

---

## The licence of the artwork

The player's own code is MIT licensed; see `LICENSE`.  The artwork is
the project's own work, and the project owner is publishing it as part
of OldSkul Player - in the repository, in the application and in the
built executable.

**The MIT licence is not applied to the artwork.**  A licence is a
statement about what the person granting it is entitled to grant, and
the MIT text is written for software.  The artwork is therefore
distributed under the following notice instead:

> The Skull Relic artwork and the visual assets that go with it are
> the original work of the OldSkul Player project, created for the
> project with the assistance of ChatGPT image generation. They are
> distributed with OldSkul Player under the same terms as the
> project's source code: see `LICENSE`.

The code that draws the artwork - the masks, the engraving, the
lighting - is MIT licensed in the ordinary way, because that is the
project's own code.

---

## What is not the project's

| | |
|---|---|
| The sounds | third-party recordings, each credited in `src/oldskul/skull/assets/skull_relic/sounds/LICENSES.md` and in `THIRD-PARTY-NOTICES.md` |
| The libraries | PySide6, shiboken6, Qt, FFmpeg, TinyTag, the winrt bindings, Python and OpenSSL - all under their own licences |
| The fonts | drawn by the system, not shipped |
| The pictures of the development work | the project's own |
