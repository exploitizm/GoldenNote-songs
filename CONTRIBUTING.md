# Submit a song

1. Fork this repository and create a branch from the latest main.
2. Add one chart under `songs/`. Use **Add file → Upload files** on GitHub or
   work locally and run `make validate` before pushing.
3. Open a pull request against main. Keep it in draft while testing.
4. Check the validation log. Push corrections to the same branch. If main changes,
   update your branch and wait for the new run.

When automation is enabled, a passing non-draft PR adding exactly one regular
chart can merge automatically. Submit fixes, removals or tooling changes separately
for maintainer review. Keep the filename stable for corrections.

## Chart rules

- Use `songs/a/artist-title.txt`. The folder matches the first letter or digit of
  the filename. Use lowercase ASCII letters, digits and single hyphens, with at least
  two words. The entire path must fit in 128 characters.
- Submit a non-executable UTF-8 file up to 1 MiB with LF newlines. Use spaces,
  no tabs. Include only the chart. Leave out audio, videos and images.
- Supply #ARTIST, #TITLE, a positive #BPM and #VIDEO:v= followed by exactly
  11 YouTube ID characters. Include #LANGUAGE and #YEAR when known.
  Use each header once and omit ALLKARAOKE_ headers.
- End with a single E. Use positive note lengths, no overlaps within a voice
  and at least one scored note per voice. Use P1 and P2 for duets.
  Fix all parser warnings and errors.
- The filename ID, scoring fingerprint and combination of video, artist and
  title must each be unique across the catalogue.
- Play the video and check timing and lyrics yourself. Automated checks only
  validate the format and chart data. They cannot confirm video availability
  or musical accuracy.

See [the original test chart](tests/example.txt) for the format. Its video ID
is fictional. Replace the sample metadata, video ID and notes before submitting.
