# Quick and simple art matting software.

Real world live example: 

https://micheleclamp.com/product/campion-center-weston-ma-watercolor-painting/

## Running

```
jcuff@midnight ImageMatter % python3 double_mat_4.py Campion.jpg 14 10 2.5 --frame-width 0 -o ./Campion_Matted.jpg
Artwork:          14.0" x 10.0"  →  4200 x 3000 px
Outer mat:        2.5"  →  750 px
Inner accent mat:           90 px
Final canvas:      8050 x 6850 px

Saved: ./Campion_Matted.jpg
jcuff@midnight ImageMatter % 
```

## Example 

<img src="Campion.jpg" width="700">

## Result

<img src="Campion_Matted.jpg" width="700">


## Usage

```
jcuff@midnight ImageMatter % python3 ./double_mat_4.py --help
usage: double_mat_4.py [-h] [-o OUTPUT_IMAGE] [--frame-width INCHES]
                       [--frame-depth INCHES] [--frame-color COLOR]
                       input_image width_in height_in mat_depth_in

Add a double mat (and optional frame) to an artwork image.

positional arguments:
  input_image           Path to artwork image
  width_in              Artwork width in inches
  height_in             Artwork height in inches
  mat_depth_in          Outer mat depth in inches

options:
  -h, --help            show this help message and exit
  -o, --output OUTPUT_IMAGE
                        Output file path
  --frame-width INCHES  Frame width in inches (enables frame)
  --frame-depth INCHES  Frame depth/bevel in inches (default: half of frame-width)
  --frame-color COLOR   Frame color as R,G,B or #RRGGBB (e.g. 80,60,40 or #503C28)

double_mat.py — Add a double mat (and optional frame) on a gray background.

The image is resized to match the specified physical dimensions at 300 DPI.
Mat depth is in inches and applies to the outer mat. The inner accent mat is
auto-sized. Both mats share the same color; edge shading gives the inner mat
definition. The background drop shadow is soft and natural-looking.

An optional frame can be added outside the mat with configurable width, depth
(simulated via bevel shading), and color.

Usage:
    python double_mat.py <input> <width_in> <height_in> <mat_in> [options]

Required arguments:
    input_image      Path to artwork image
    width_in         Artwork width in inches  (e.g. 10)
    height_in        Artwork height in inches (e.g. 8)
    mat_depth_in     Outer mat depth in inches (e.g. 3)

Optional arguments:
    -o OUTPUT        Output file path (default: <input>_matted.<ext>)
    --frame-width W  Frame width in inches (e.g. 1.5)  [enables frame]
    --frame-depth D  Frame depth in inches for bevel effect (e.g. 0.75)
    --frame-color C  Frame color as R,G,B or hex  (e.g. 80,60,40 or #503C28)

Examples:
    # Mat only
    python double_mat.py painting.jpg 10 8 3

    # With a dark walnut frame
    python double_mat.py painting.jpg 10 8 3 --frame-width 1.5 --frame-depth 0.75 --frame-color 60,45,30

    # With a white frame, custom output
    python double_mat.py painting.jpg 16 12 4 --frame-width 2 --frame-depth 1 --frame-color #F0EDE8 -o output.jpg
```

(note, the walnut frames and other stuff will come at some point when we get more credits for the AI)
