# Hosting the website on Amazon S3

The whole site (the patch notes, the move viewer and the memory map) is static files: HTML and
JavaScript, no server code. `tools/build_site.py` puts it all in one folder that any static
host can serve.

## 1. Build the folder

```
python tools/sprite_dump.py rom/<your disc>   # once: the sprites, from your copy of the game
python tools/select_screen.py                 # once: the character select's art, for Mod Builder
python tools/build_site.py --gzip
```

This writes `site/` (it is in `.gitignore`):

| File | What it is |
|---|---|
| `index.html` | the patch notes again, for the folder's own address |
| `patch_notes.html` | the players' page, linking to the two tools |
| `docs/moves.html`, `docs/memory_map.html` | the move viewer and the memory map |
| `docs/*.js` | the move viewer's data |
| `docs/wakeup/*.js` | the wake-up explorer's scenes as Flycast played them, a file a pair (about 9 MB before compression) |
| `docs/sprites/*.js` | the sprites (about 52 MB before compression) |

`--gzip` compresses every file under its own name, so the sprites download at about a quarter
of their size. S3 serves files exactly as stored, so a gzipped folder must be uploaded with
`Content-Encoding: gzip` (step 3). Leave `--gzip` off for a host that compresses by itself
(Cloudflare Pages, Netlify, nginx with gzip on).

The sprites are the game's own art, read from your copy of the disc. `--no-sprites` builds the
site without them; the move viewer then says how to make them locally.

## 2. Make the bucket (once)

With the [AWS CLI](https://aws.amazon.com/cli/) signed in (`aws configure`):

```
aws s3 mb s3://BUCKET --region us-east-1
aws s3 website s3://BUCKET --index-document index.html
aws s3api put-public-access-block --bucket BUCKET --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=false,RestrictPublicBuckets=false
aws s3api put-bucket-policy --bucket BUCKET --policy '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":"*","Action":"s3:GetObject","Resource":"arn:aws:s3:::BUCKET/*"}]}'
```

The site is then at `http://BUCKET.s3-website-us-east-1.amazonaws.com/`. For HTTPS and your own
domain, put a CloudFront distribution in front of the bucket (its origin is the website
endpoint above); CloudFront can also compress for you, in which case build without `--gzip`.

## 3. Upload

Built with `--gzip`:

```
aws s3 sync site/ s3://BUCKET/ --delete --content-encoding gzip --cache-control "max-age=300"
```

Built without it:

```
aws s3 sync site/ s3://BUCKET/ --delete --cache-control "max-age=300"
```

The CLI sets each file's type from its name (`.html` as `text/html`, `.js` as
`text/javascript`). Run the build and the sync again after any change.

## In a folder of a bucket you already have

The site can share a bucket with another website: upload it into a folder of its own, and it is
at `https://your.domain/FOLDER/`. Every link in it is relative, so nothing needs changing.

```
aws s3 sync site/ s3://BUCKET/FOLDER/ --delete --content-encoding gzip --cache-control "max-age=300"
aws cloudfront create-invalidation --distribution-id DISTRIBUTION --paths "/FOLDER*"
```

Keep `FOLDER/` in the sync's target: `--delete` removes whatever in the target is not in `site/`,
so a sync to the bucket's root would delete the other website. The invalidation makes CloudFront
drop its cached copies at once rather than when they expire.

A CloudFront distribution may serve `FOLDER/index.html` at `/FOLDER` as well as at `/FOLDER/`.
Without the slash a browser would read the page's relative links from the folder above
(`/docs/moves.html` in place of `/FOLDER/docs/moves.html`), so `index.html` adds the slash to
the address as it loads.

## Links between the pages

The folder keeps the repo's layout: the patch notes at the top, the tools in `docs/`. Links and
addresses work the same as on this computer (`docs/moves.html#7/21/3`,
`docs/memory_map.html#char+1A1`). Built by `build_site.py`, the patch notes show the links to
the tools, which the GitHub Pages copy leaves out.
