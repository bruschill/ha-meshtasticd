#!/bin/bash
# Run from the repository root on macOS with ImageMagick.
set -eu
magick -background none -density 480 artwork/mark.svg -resize 128x128 -strip PNG32:meshtasticd/icon.png
magick -size 900x300 xc:none -fill '#0b253a' -draw 'roundrectangle 0,0 899,299 66,66' \
    \( meshtasticd/icon.png -resize 270x270 +repage \) \
    -geometry +14+15 -composite +geometry -density 72 -font '/System/Library/Fonts/Supplemental/Arial Bold.ttf' \
    -fill '#52e4bd' -pointsize 54 -annotate +309+102 'M E S H' \
    -fill white -pointsize 139 -annotate +301+224 'Tadpole' -resize 300x100 -strip PNG32:meshtasticd/logo.png
