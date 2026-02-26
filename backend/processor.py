import os
import sys
import torch
import numpy as np
from PIL import Image, ImageFilter
import subprocess
import shutil
from pathlib import Path
import importlib.util

# Import SAM2 using importlib
current_dir = Path(__file__).parent.resolve()
project_root = current_dir.parent

# The actual SAM2 code is in sam2/sam2/ (nested)
sam2_inner_path = project_root / "sam2" / "sam2"
sam2_build_path = sam2_inner_path / "build_sam.py"

# Add sam2/sam2 to path (needed for other imports)
if str(sam2_inner_path) not in sys.path:
    sys.path.insert(0, str(sam2_inner_path))

# Load the build_sam module directly
spec = importlib.util.spec_from_file_location("build_sam", sam2_build_path)
build_sam_module = importlib.util.module_from_spec(spec)
sys.modules['build_sam'] = build_sam_module
spec.loader.exec_module(build_sam_module)

# Now we can use it
build_sam2_video_predictor = build_sam_module.build_sam2_video_predictor

class VideoProcessor:
    def __init__(self):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        print(f"Using device: {self.device}")
        
        if self.device.type == "cuda":
            torch.autocast("cuda", dtype=torch.float16).__enter__()
        
        # Update paths - checkpoints are in sam2/ (outer folder)
        project_root = Path(__file__).parent.parent.resolve()
        self.sam2_checkpoint = str(project_root / "sam2" / "checkpoints" / "sam2.1_hiera_large.pt")
        self.sam2_config = str(project_root / "sam2" / "sam2" / "configs" / "sam2.1" / "sam2.1_hiera_l.yaml")
        self.animegan_weights = {
            "paprika": str(project_root / "sam2" / "animegan2-pytorch" / "weights" / "face_paint_512_v2.pt")
        }
        
        print(f"SAM2 checkpoint: {self.sam2_checkpoint}")
        print(f"SAM2 config: {self.sam2_config}")
        
    def process_video(self, input_video, output_video, effect, subjects, progress_callback=None):
        """
        Process video with SAM 2 and effects
        subjects: list of subjects, each subject is a list of 2 points
        """
        project_root = Path(__file__).parent.parent.resolve()
        
        frames_dir = "temp_frames"
        output_dir = "temp_output"
        
        os.makedirs(frames_dir, exist_ok=True)
        os.makedirs(output_dir, exist_ok=True)
        
        try:
            # Step 1: Extract frames
            if progress_callback:
                progress_callback(5, "Extracting frames from video...")
            
            subprocess.run([
                "ffmpeg", "-i", input_video,
                "-vf", "select=not(mod(n\\,2))",
                "-vsync", "vfr",
                "-q:v", "2",
                "-start_number", "0",
                f"{frames_dir}/%05d.jpg"
            ], check=True, capture_output=True)
            
            # Step 2: Load SAM 2
            if progress_callback:
                progress_callback(10, "Loading SAM 2 model...")
            
            predictor = build_sam2_video_predictor(
                self.sam2_config, 
                self.sam2_checkpoint, 
                device=self.device
            )
            
            # Step 3: Get frames
            frame_names = [p for p in os.listdir(frames_dir) if p.endswith(('.jpg', '.png', '.jpeg'))]
            frame_names.sort(key=lambda p: int(os.path.splitext(p)[0]))
            total_frames = len(frame_names)
            
            if progress_callback:
                progress_callback(15, f"Found {total_frames} frames")
            
            # Step 4: Initialize tracking for all subjects
            inference_state = predictor.init_state(video_path=frames_dir)
            predictor.reset_state(inference_state)
            
            # Add all subjects
            for obj_id, subject_points in enumerate(subjects, start=1):
                points_array = np.array(subject_points, dtype=np.float32)
                labels_array = np.array([1] * len(subject_points), dtype=np.int32)
                
                predictor.add_new_points(
                    inference_state=inference_state,
                    frame_idx=0,
                    obj_id=obj_id,
                    points=points_array,
                    labels=labels_array,
                )
            
            if progress_callback:
                progress_callback(20, f"Tracking {len(subjects)} subjects...")
            
            # Step 5: Propagate segmentation
            video_segments = {}
            for out_frame_idx, out_obj_ids, out_mask_logits in predictor.propagate_in_video(inference_state):
                video_segments[out_frame_idx] = {
                    out_obj_id: (out_mask_logits[i] > 0.0).cpu().numpy()
                    for i, out_obj_id in enumerate(out_obj_ids)
                }
                
                if progress_callback and out_frame_idx % 10 == 0:
                    progress = 20 + int((out_frame_idx / total_frames) * 40)
                    progress_callback(progress, f"Segmenting frame {out_frame_idx}/{total_frames}")
            
            # Step 6: Load effect model if cartoonify
            animegan_model = None
            if effect == 'cartoonify':
                if progress_callback:
                    progress_callback(60, "Loading cartoonify model...")
                
                # Add animegan2 path - it's in sam2/animegan2-pytorch/
                animegan_path = project_root / "sam2" / "animegan2-pytorch"
                if str(animegan_path) not in sys.path:
                    sys.path.insert(0, str(animegan_path))
                
                from model import Generator
                
                # Use paprika style
                animegan_model = Generator()
                animegan_model.load_state_dict(
                    torch.load(self.animegan_weights['paprika'], map_location=self.device)
                )
                animegan_model.to(self.device).eval()
            
            # Step 7: Apply effects and save frames
            if progress_callback:
                progress_callback(65, "Applying effects to frames...")
            
            for frame_idx in range(total_frames):
                frame = np.array(Image.open(os.path.join(frames_dir, frame_names[frame_idx])))
                
                if frame_idx in video_segments:
                    # Combine all subject masks
                    combined_mask = None
                    for mask in video_segments[frame_idx].values():
                        m = np.squeeze(mask)
                        if m.ndim > 2:
                            m = m[0]
                        
                        if m.shape != (frame.shape[0], frame.shape[1]):
                            mask_uint8 = (m * 255).astype(np.uint8)
                            mask_resized = Image.fromarray(mask_uint8).resize((frame.shape[1], frame.shape[0]))
                            m = (np.array(mask_resized) > 127).astype(np.float32)
                        else:
                            m = m.astype(np.float32)
                        
                        if combined_mask is None:
                            combined_mask = m
                        else:
                            combined_mask = np.maximum(combined_mask, m)
                    
                    # Apply effect
                    if effect == 'blur':
                        processed_bg = self._apply_blur(frame)
                    elif effect == 'pixelate':
                        processed_bg = self._apply_pixelate(frame)
                    elif effect == 'cartoonify':
                        processed_bg = self._apply_cartoonify(frame, animegan_model)
                    else:
                        processed_bg = self._apply_blur(frame)
                    
                    mask_3channel = np.stack([combined_mask] * 3, axis=-1)
                    output_frame = frame * mask_3channel + processed_bg * (1 - mask_3channel)
                    output_frame = output_frame.astype(np.uint8)
                else:
                    output_frame = frame
                
                Image.fromarray(output_frame).save(os.path.join(output_dir, f"{frame_idx:05d}.png"))
                
                if progress_callback and frame_idx % 10 == 0:
                    progress = 65 + int((frame_idx / total_frames) * 25)
                    progress_callback(progress, f"Processing frame {frame_idx}/{total_frames}")
            
            # Step 8: Recombine video
            if progress_callback:
                progress_callback(90, "Recombining frames into video...")
            
            subprocess.run([
                "ffmpeg", "-framerate", "15",
                "-i", f"{output_dir}/%05d.png",
                "-c:v", "libx264",
                "-r", "15",
                "-y",
                output_video
            ], check=True, capture_output=True)
            
            if progress_callback:
                progress_callback(100, "Processing completed!")
            
        finally:
            # Cleanup
            shutil.rmtree(frames_dir, ignore_errors=True)
            shutil.rmtree(output_dir, ignore_errors=True)
    
    def _apply_blur(self, frame):
        return np.array(Image.fromarray(frame).filter(ImageFilter.GaussianBlur(radius=30)))
    
    def _apply_pixelate(self, frame, pixel_size=16):
        height, width = frame.shape[:2]
        temp = Image.fromarray(frame).resize(
            (width // pixel_size, height // pixel_size), 
            resample=Image.NEAREST
        )
        return np.array(temp.resize((width, height), resample=Image.NEAREST))
    
    def _apply_cartoonify(self, frame, model):
        img_pil = Image.fromarray(frame).convert('RGB')
        max_size = 720
        
        if max(img_pil.size) > max_size:
            ratio = max_size / max(img_pil.size)
            new_size = tuple([int(x * ratio) for x in img_pil.size])
            img_pil = img_pil.resize(new_size, Image.LANCZOS)
            original_size = frame.shape[:2][::-1]
        else:
            original_size = None
        
        img_tensor = torch.from_numpy(np.array(img_pil)).permute(2, 0, 1).unsqueeze(0).float() / 127.5 - 1.0
        img_tensor = img_tensor.to(self.device)
        
        with torch.no_grad():
            cartoon_tensor = model(img_tensor)
        
        cartoon = cartoon_tensor.squeeze(0).permute(1, 2, 0).cpu().numpy()
        cartoon = ((cartoon + 1) * 127.5).clip(0, 255).astype(np.uint8)
        
        if original_size:
            cartoon = np.array(Image.fromarray(cartoon).resize(original_size, Image.LANCZOS))
        
        return cartoon