# Using the library

The SSR are kept as plain text files, one per chapter, in a version-controlled repository on GitHub.
The website, the search index and the PDF are all generated from those files, so they can never
disagree with each other.

## Why not a PDF?

| With a PDF | With the library |
|---|---|
| Changes are tracked by hand in Word, then re-exported | Every change is recorded automatically: who, when, why, and the exact words |
| Reviewers comment on a separate list ("15.1.3 change V2.0 to V3.0…") | Reviewers comment directly on the line being changed |
| Broken cross-references are found by readers, if at all | A [health check](../review/health-check.md) finds them on every change |
| Page numbers and indexes go stale when a chapter is removed | There are no page numbers to go stale; the index is generated |
| Linking to a rule means "see page 47, rule 24.9.4" | Every rule has a permanent link |
| Two rulebooks (New SSR + old SSR) to be read in conjunction | One book; old chapter numbers are mapped and old links still work |

## Rule numbers are permanent

Once a rule number is published it is never reused. If a rule is deleted it is marked
*rescinded* and its number stays retired, the way legislation is maintained. This means a reference
to a rule in an old match program or a past protest ruling never silently points at a different rule.
Retired and renumbered chapters are listed under [former chapter numbers](../ssr/former-numbering.md).

## Who can see it

The SSR are copyright to the NRAA and are for use by NRAA members and affiliated clubs
([Rule 1.1.2](../ssr/chapter-01-intent-of-the-rules.md#1.1.2)). The repository is private. The NRAA decides whether the published website
is public (as the PDFs on the NRAA website are today) or restricted to members, and whether any
limited-distribution chapter is held in a restricted section.
