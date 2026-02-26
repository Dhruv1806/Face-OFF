import os
import torch
import numpy as np
import matplotlib.pyplot as plt
from PIL import Image
from sam2.build_sam import build_sam2_video_predictor
import subprocess
import shutil
import sys

# Add animegan2 to path
sys.path.append('./animegan2-pytorch')

# ============================================================================
# CONFIGURATION
# ============================================================================

INPUT_VIDEO = "Test_Video/me.mp4"
FRAMES_DIR = "frames"
OUTPUT_DIR = "output"
FINAL_VIDEO = "final_output.mp4"
FPS = 15

# SAM 2 Model Configuration
sam2_checkpoint = "./checkpoints/sam2.1_hiera_large.pt"
model_cfg = "configs/sam2.1/sam2.1_hiera_l.yaml"

# AnimeGAN2 Configuration
ANIMEGAN_WEIGHTS = "./animegan2-pytorch/weights/celeba_distill.pt"

# ============================================================================
# EFFECT SELECTION
# ============================================================================

print("=" * 60)
print("BACKGROUND EFFECT SELECTION")
print("=" * 60)
print("Choose background anonymization effect:")
print("1. Blur")
print("2. Pixelate")
print("3. Cartoonify ")
print("4. Black and White")

effect_choice = input("\nEnter your choice (1-4): ")

EFFECTS = {
    "1": "blur",
    "2": "pixelate",
    "3": "cartoonify",
    "4": "bw"
}

if effect_choice not in EFFECTS:
    print("Invalid choice! Using blur as default.")
    effect_choice = "1"

EFFECT = EFFECTS[effect_choice]
print(f"✓ Selected effect: {EFFECT.upper()}")

# ============================================================================
# LOAD ANIMEGAN2 MODEL (if cartoonify selected)
# ============================================================================

animegan_model = None
if EFFECT == "cartoonify":
    print("\nLoading AnimeGAN2 model...")
    try:
        from model import Generator
        
        if torch.cuda.is_available():
            device = torch.device("cuda")
        else:
            device = torch.device("cpu")
        
        animegan_model = Generator()
        animegan_model.load_state_dict(torch.load(ANIMEGAN_WEIGHTS, map_location=device))
        animegan_model.to(device).eval()
        print("✓ AnimeGAN2 model loaded")
    except Exception as e:
        print(f"⚠ Error loading AnimeGAN2: {e}")
        print("Falling back to blur effect")
        EFFECT = "blur"

# ============================================================================
# STEP 1: FRAGMENT VIDEO INTO FRAMES
# ============================================================================

print("\n" + "=" * 60)
print("STEP 1: Fragmenting video into frames...")
print("=" * 60)

# Clean up old frames if they exist
if os.path.exists(FRAMES_DIR):
    shutil.rmtree(FRAMES_DIR)
os.makedirs(FRAMES_DIR)

# Extract ALL frames using ffmpeg
# ffmpeg_command = [
#     "ffmpeg",
#     "-i", INPUT_VIDEO,
#     "-q:v", "2",
#     "-start_number", "0",
#     f"{FRAMES_DIR}/%05d.jpg"
# ]

ffmpeg_command = [
    "ffmpeg",
    "-i", INPUT_VIDEO,
    # "-vf", "select=not(mod(n\\,2))",
    # "-vsync", "vfr",
    "-q:v", "2",
    "-start_number", "0",
    f"{FRAMES_DIR}/%05d.jpg"
]
subprocess.run(ffmpeg_command, check=True)
print(f"✓ Frames extracted to {FRAMES_DIR}/")

# ============================================================================
# STEP 2: PROCESS FRAMES WITH SAM 2
# ============================================================================

print("\n" + "=" * 60)
print("STEP 2: Processing frames with SAM 2...")
print("=" * 60)

# Setup device
if torch.cuda.is_available():
    device = torch.device("cuda")
    print("✓ Using GPU (CUDA)")
else:
    device = torch.device("cpu")
    print("⚠ Using CPU (will be slower)")

if device.type == "cuda":
    torch.autocast("cuda", dtype=torch.float16).__enter__()

# Load SAM 2 model
print("Loading SAM 2 model...")
predictor = build_sam2_video_predictor(model_cfg, sam2_checkpoint, device=device)
print("✓ Model loaded")

# Get frame names
frame_names = [
    p for p in os.listdir(FRAMES_DIR) 
    if os.path.splitext(p)[-1] in [".png", ".jpg", ".jpeg"]
]
frame_names.sort(key=lambda p: int(os.path.splitext(p)[0]))

print(f"✓ Found {len(frame_names)} frames")

# Show first frame for point selection
print("\nDisplaying first frame for point selection...")
frame_idx = 0
first_frame = Image.open(os.path.join(FRAMES_DIR, frame_names[frame_idx]))

plt.figure(figsize=(12, 8))
plt.title("Click TWO points on the subject you want to track, then close the window")
plt.imshow(first_frame)
plt.axis('off')

# Collect points from user clicks
points_list = []

def onclick(event):
    if event.xdata is not None and event.ydata is not None:
        x, y = int(event.xdata), int(event.ydata)
        points_list.append([x, y])
        plt.plot(x, y, 'g*', markersize=20, markeredgecolor='white', markeredgewidth=2)
        plt.draw()
        print(f"Point {len(points_list)}: [{x}, {y}]")
        
        if len(points_list) == 2:
            print("✓ Two points selected! Close the window to continue...")

cid = plt.gcf().canvas.mpl_connect('button_press_event', onclick)
plt.show()

if len(points_list) != 2:
    print("Error: You must select exactly 2 points!")
    exit()

points = np.array(points_list, dtype=np.float32)
labels = np.array([1, 1], dtype=np.int32)

print(f"\nSelected points: {points}")

# Initialize SAM 2 predictor
print("Initializing SAM 2 video predictor...")
inference_state = predictor.init_state(video_path=FRAMES_DIR)
predictor.reset_state(inference_state)

# Add points for tracking
ann_frame_idx = 0
ann_obj_id = 1

_, out_obj_ids, out_mask_logits = predictor.add_new_points(
    inference_state=inference_state,
    frame_idx=ann_frame_idx,
    obj_id=ann_obj_id,
    points=points,
    labels=labels,
)

print("✓ Tracking initialized")

# Show segmentation on first frame
print("Showing segmentation on first frame...")
mask = (out_mask_logits[0] > 0.0).cpu().numpy()

plt.figure(figsize=(12, 8))
plt.title("Segmentation Preview - First Frame")
plt.imshow(first_frame)

# Overlay mask
h, w = mask.shape[-2:]
mask_squeezed = np.squeeze(mask)
mask_image = mask_squeezed.reshape(h, w, 1) * np.array([0, 1, 0, 0.6]).reshape(1, 1, -1)
plt.imshow(mask_image)
plt.plot(points[:, 0], points[:, 1], 'g*', markersize=20, markeredgecolor='white', markeredgewidth=2)
plt.axis('off')
plt.show()

print("Press Enter to continue with full video processing...")
input()

# Propagate through all frames
print("\nPropagating segmentation through all frames...")
video_segments = {}
for out_frame_idx, out_obj_ids, out_mask_logits in predictor.propagate_in_video(inference_state):
    video_segments[out_frame_idx] = {
        out_obj_id: (out_mask_logits[i] > 0.0).cpu().numpy()
        for i, out_obj_id in enumerate(out_obj_ids)
    }
    if (out_frame_idx + 1) % 10 == 0:
        print(f"  Processed {out_frame_idx + 1}/{len(frame_names)} frames")

print(f"✓ All {len(frame_names)} frames processed")

# ============================================================================
# EFFECT FUNCTIONS
# ============================================================================

def apply_blur(frame):
    """Apply Gaussian blur"""
    from PIL import ImageFilter
    frame_pil = Image.fromarray(frame)
    blurred_pil = frame_pil.filter(ImageFilter.GaussianBlur(radius=30))
    return np.array(blurred_pil)

def apply_pixelate(frame, pixel_size=16):
    """Apply pixelation effect"""
    height, width = frame.shape[:2]
    # Downscale
    temp = Image.fromarray(frame).resize(
        (width // pixel_size, height // pixel_size),
        resample=Image.NEAREST
    )
    # Upscale back
    return np.array(temp.resize((width, height), resample=Image.NEAREST))

def apply_cartoonify(frame, model, device):
    """Apply AnimeGAN2 cartoonification"""
    # Prepare image for AnimeGAN2
    img_pil = Image.fromarray(frame).convert('RGB')
    
    # Resize if too large (AnimeGAN2 works best with smaller images)
    max_size = 720
    if max(img_pil.size) > max_size:
        ratio = max_size / max(img_pil.size)
        new_size = tuple([int(x * ratio) for x in img_pil.size])
        img_pil = img_pil.resize(new_size, Image.LANCZOS)
        original_size = frame.shape[:2][::-1]
    else:
        original_size = None
    
    # Convert to tensor
    img_tensor = torch.from_numpy(np.array(img_pil)).permute(2, 0, 1).unsqueeze(0).float() / 127.5 - 1.0
    img_tensor = img_tensor.to(device)
    
    # Generate cartoon
    with torch.no_grad():
        cartoon_tensor = model(img_tensor)
    
    # Convert back to image
    cartoon = cartoon_tensor.squeeze(0).permute(1, 2, 0).cpu().numpy()
    cartoon = ((cartoon + 1) * 127.5).clip(0, 255).astype(np.uint8)
    
    # Resize back if needed
    if original_size:
        cartoon = np.array(Image.fromarray(cartoon).resize(original_size, Image.LANCZOS))
    
    return cartoon

def apply_bw(frame):
    """Convert to black and white"""
    gray = np.dot(frame[...,:3], [0.299, 0.587, 0.114])
    return np.stack([gray]*3, axis=-1).astype(np.uint8)

# ============================================================================
# SAVE PROCESSED FRAMES
# ============================================================================

print(f"\nSaving processed frames with {EFFECT.upper()} effect...")
if os.path.exists(OUTPUT_DIR):
    shutil.rmtree(OUTPUT_DIR)
os.makedirs(OUTPUT_DIR)

for frame_idx in range(len(frame_names)):
    # Load original frame
    frame = np.array(Image.open(os.path.join(FRAMES_DIR, frame_names[frame_idx])))
    
    # Get mask for this frame
    if frame_idx in video_segments:
        mask = list(video_segments[frame_idx].values())[0]
        
        # Handle mask dimensions
        mask = np.squeeze(mask)
        if mask.ndim > 2:
            mask = mask[0]
        
        # Resize mask to match frame size if needed
        if mask.shape != (frame.shape[0], frame.shape[1]):
            mask_uint8 = (mask * 255).astype(np.uint8)
            mask_resized = Image.fromarray(mask_uint8).resize((frame.shape[1], frame.shape[0]))
            mask = (np.array(mask_resized) > 127).astype(np.float32)
        else:
            mask = mask.astype(np.float32)
        
        # Apply selected effect to background
        if EFFECT == "blur":
            processed_bg = apply_blur(frame)
        elif EFFECT == "pixelate":
            processed_bg = apply_pixelate(frame)
        elif EFFECT == "cartoonify":
            processed_bg = apply_cartoonify(frame, animegan_model, device)
        elif EFFECT == "bw":
            processed_bg = apply_bw(frame)
        else:
            processed_bg = apply_blur(frame)  # Default
        
        # Apply mask - keep subject sharp, apply effect to background
        mask_3channel = np.stack([mask] * 3, axis=-1)
        output_frame = frame * mask_3channel + processed_bg * (1 - mask_3channel)
        output_frame = output_frame.astype(np.uint8)
    else:
        output_frame = frame
    
    # Save frame
    output_path = os.path.join(OUTPUT_DIR, f"{frame_idx:05d}.png")
    Image.fromarray(output_frame).save(output_path)
    
    if (frame_idx + 1) % 10 == 0:
        print(f"  Saved {frame_idx + 1}/{len(frame_names)} frames")

print(f"✓ Processed frames saved to {OUTPUT_DIR}/")

# ============================================================================
# STEP 3: RECOMBINE FRAMES INTO VIDEO
# ============================================================================

print("\n" + "=" * 60)
print("STEP 3: Recombining frames into final video...")
print("=" * 60)

# Combine frames back into video
ffmpeg_combine = [
    "ffmpeg",
    "-framerate", str(FPS),
    "-i", f"{OUTPUT_DIR}/%05d.png",
    "-c:v", "libx264",
    "-r", str(FPS),
    "-y",
    FINAL_VIDEO
]

subprocess.run(ffmpeg_combine, check=True)
print(f"✓ Final video created: {FINAL_VIDEO}")

# ============================================================================
# CLEANUP
# ============================================================================

print("\n" + "=" * 60)
print("CLEANUP")
print("=" * 60)

cleanup = input("Do you want to delete intermediate frames? (y/n): ")
if cleanup.lower() == 'y':
    shutil.rmtree(FRAMES_DIR)
    shutil.rmtree(OUTPUT_DIR)
    print("✓ Intermediate frames deleted")
else:
    print("✓ Intermediate frames kept")

print("\n" + "=" * 60)
print("DONE! ✓")
print("=" * 60)
print(f"Your processed video is ready: {FINAL_VIDEO}")
print(f"Effect applied: {EFFECT.upper()}")