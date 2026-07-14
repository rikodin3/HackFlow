import React from 'react';
import { Upload, Loader2, Image as ImageIcon } from 'lucide-react';
import { toast } from 'sonner';
import { api, ApiError } from '@/api/client';
import type { UserProfileOut } from '@/types/user';
import { cn } from '@/lib/cn';

interface AvatarUploaderProps {
  currentAvatarUrl: string | null;
  onUploadSuccess: (newUrl: string) => void;
}

export const AvatarUploader: React.FC<AvatarUploaderProps> = ({
  currentAvatarUrl,
  onUploadSuccess,
}) => {
  const [dragActive, setDragActive] = React.useState(false);
  const [uploading, setUploading] = React.useState(false);
  const fileInputRef = React.useRef<HTMLInputElement>(null);

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleUpload = async (file: File) => {
    // Validation
    if (!file.type.startsWith('image/')) {
      toast.error('Only image files are permitted.');
      return;
    }
    const maxSize = 5 * 1024 * 1024; // 5MB
    if (file.size > maxSize) {
      toast.error('Image file size must be less than 5MB.');
      return;
    }

    setUploading(true);
    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await api.post<UserProfileOut>('/users/me/avatar', formData);
      if (response.avatar_url) {
        onUploadSuccess(response.avatar_url);
        toast.success('Avatar updated successfully!');
      } else {
        toast.error('Failed to retrieve uploaded image URL.');
      }
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        toast.error(err.message || 'Avatar upload failed.');
      } else {
        toast.error('Network connection issue. Please retry.');
      }
    } finally {
      setUploading(false);
      setDragActive(false);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);

    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleUpload(e.dataTransfer.files[0]);
    }
  };

  const handleFileInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      handleUpload(e.target.files[0]);
    }
  };

  const onButtonClick = () => {
    fileInputRef.current?.click();
  };

  return (
    <div className="flex flex-col gap-4 select-none">
      <div className="flex flex-col gap-1">
        <h4 className="text-sm font-bold tracking-tight text-hf-text-primary">
          Profile Avatar
        </h4>
        <p className="text-xs text-hf-text-secondary">
          Upload an image from your device to represent yourself on the dashboard.
        </p>
      </div>

      <div className="flex flex-col sm:flex-row items-center gap-6">
        {/* Current avatar preview */}
        <div className="h-24 w-24 rounded-full border border-hf-border bg-hf-bg-tertiary shadow-md overflow-hidden relative flex items-center justify-center shrink-0">
          {currentAvatarUrl ? (
            <img src={currentAvatarUrl} alt="Avatar Preview" className="h-full w-full object-cover" />
          ) : (
            <ImageIcon className="h-8 w-8 text-hf-text-tertiary" />
          )}

          {uploading && (
            <div className="absolute inset-0 bg-black/60 flex items-center justify-center text-white">
              <Loader2 className="h-5 w-5 animate-spin" />
            </div>
          )}
        </div>

        {/* Drag and Drop Zone */}
        <div
          onDragEnter={handleDrag}
          onDragOver={handleDrag}
          onDragLeave={handleDrag}
          onDrop={handleDrop}
          onClick={onButtonClick}
          className={cn(
            'flex-1 w-full border border-dashed rounded-2xl py-6 px-4 flex flex-col items-center justify-center text-center cursor-pointer transition-all duration-200 min-h-[100px]',
            dragActive
              ? 'border-hf-accent-end bg-hf-accent-end/5 scale-[0.99]'
              : 'border-hf-border hover:border-hf-text-tertiary/70 bg-hf-bg-tertiary/20'
          )}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            onChange={handleFileInputChange}
            className="hidden"
          />

          <Upload className="h-5 w-5 text-hf-text-secondary mb-2" />
          <span className="text-xs font-semibold text-hf-text-primary">
            Drag your avatar here, or <span className="text-hf-accent-end hover:underline">browse</span>
          </span>
          <span className="text-[10px] text-hf-text-tertiary font-medium mt-1 uppercase tracking-wider">
            Supports PNG, JPEG, WEBP (Max 5MB)
          </span>
        </div>
      </div>
    </div>
  );
};
