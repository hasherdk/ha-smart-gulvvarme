# Smart Gulvvarme icon

The [integration icon](../../custom_components/smart_gulvvarme/brand/icon.png)
comes from the [official logo](https://cdn.sanity.io/images/zxu3u9r4/production/e1699ad2b67bbf3ce63bb160c748d8217c079776-721x187.png)
on the [Smart Gulvvarme press page](https://www.smart-gulvvarme.dk/presse).
Smart Gulvvarme retains the rights to its logo and has granted permission
to use it in this integration. The project's [Apache License 2.0](../../LICENSE)
does not cover the logo or the icon derived from it.

To reproduce the icon, save the 721 × 187 logo as `logo.png` and run
ImageMagick from the repository root. Trim the house before resizing it to
fill the width. Its proportions leave 9 transparent rows above and 10 below.

```sh
magick logo.png -crop 200x187+0+0 +repage -trim +repage \
  -filter Lanczos -resize 256x -gravity center -background none \
  -extent 256x256 -strip PNG32:custom_components/smart_gulvvarme/brand/icon.png
```
