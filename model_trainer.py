import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms, models
from PIL import Image
import os
import numpy as np
from sklearn.preprocessing import MultiLabelBinarizer
from collections import Counter

class ImageDataset(Dataset):
    def __init__(self, image_paths, labels, transform=None):
        self.image_paths = image_paths
        self.labels = labels
        self.transform = transform
        
    def __len__(self):
        return len(self.image_paths)
    
    def __getitem__(self, idx):
        image = Image.open(self.image_paths[idx]).convert('RGB')
        if self.transform:
            image = self.transform(image)
        return image, self.labels[idx]


class ModelTrainer:
    def __init__(self):
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        self.model = None
        self.mlb = MultiLabelBinarizer()
        self.transform = None
        self.min_samples_per_label = 5  # 默认最小样本数
        
    def set_transforms(self, use_augmentation=True):
        if use_augmentation:
            self.transform = transforms.Compose([
                transforms.Resize((256, 256)),  # 调整大小稍大一些，便于裁剪
                transforms.RandomCrop(224),     # 随机裁剪
                transforms.RandomHorizontalFlip(p=0.5),  # 随机水平翻转
                transforms.RandomRotation(10),  # 随机旋转
                transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),  # 颜色抖动
                transforms.ToTensor(),
                transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
            ])
        else:
            self.transform = transforms.Compose([
                transforms.Resize((224, 224)),
                transforms.ToTensor(),
                transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
            ])
        
    def prepare_data(self, annotations, min_samples_per_label=5):
        self.min_samples_per_label = min_samples_per_label
        image_paths = []
        labels = []
        
        for image_path, label_list in annotations.items():
            if os.path.exists(image_path):
                image_paths.append(image_path)
                labels.append(label_list)
        
        # 过滤出现次数少的标签
        all_labels = [label for sublist in labels for label in sublist]
        label_counts = Counter(all_labels)
        print(f"原始标签统计: {dict(label_counts)}")
        
        valid_labels = {label for label, count in label_counts.items() if count >= min_samples_per_label}
        print(f"保留的标签: {valid_labels}")
        print(f"过滤掉的标签: {set(label_counts.keys()) - valid_labels}")
        
        # 过滤标签
        filtered_labels = []
        for label_list in labels:
            filtered_labels.append([label for label in label_list if label in valid_labels])
        
        # 如果某图片过滤后没有标签了，可以选择移除该图片
        valid_indices = [i for i, label_list in enumerate(filtered_labels) if label_list]
        filtered_image_paths = [image_paths[i] for i in valid_indices]
        filtered_labels = [filtered_labels[i] for i in valid_indices]
        
        print(f"原始图片数量: {len(image_paths)}, 过滤后图片数量: {len(filtered_image_paths)}")
        
        binary_labels = self.mlb.fit_transform(filtered_labels)
        
        return filtered_image_paths, binary_labels
    
    def train(self, image_paths, labels, num_epochs=20, use_augmentation=True):
        if not image_paths:
            return False
            
        # 设置数据增强
        self.set_transforms(use_augmentation)
        
        dataset = ImageDataset(image_paths, labels, self.transform)
        dataloader = DataLoader(dataset, batch_size=32, shuffle=True)
        
        self.model = models.resnet50(pretrained=True)
        num_classes = labels.shape[1]
        self.model.fc = nn.Linear(self.model.fc.in_features, num_classes)
        self.model = self.model.to(self.device)
        
        criterion = nn.BCEWithLogitsLoss()
        optimizer = optim.Adam(self.model.parameters(), lr=0.001)
        # 添加学习率调度器
        scheduler = optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode='min', factor=0.5, patience=3, verbose=True)
        
        self.model.train()
        best_loss = float('inf')
        for epoch in range(num_epochs):
            running_loss = 0.0
            for images, batch_labels in dataloader:
                images = images.to(self.device)
                batch_labels = batch_labels.to(self.device)
                
                optimizer.zero_grad()
                outputs = self.model(images)
                loss = criterion(outputs, batch_labels.float())
                loss.backward()
                optimizer.step()
                
                running_loss += loss.item()
            
            epoch_loss = running_loss/len(dataloader)
            print(f'Epoch {epoch+1}, Loss: {epoch_loss:.4f}')
            
            # 更新学习率
            scheduler.step(epoch_loss)
            
            # 保存最佳模型
            if epoch_loss < best_loss:
                best_loss = epoch_loss
                self.save_model('best_model.pth')
        
        # 训练结束后加载最佳模型
        if os.path.exists('best_model.pth'):
            self.load_model('best_model.pth')
        
        return True
    
    def predict(self, image_paths, progress_callback=None):
        if not self.model or not image_paths:
            return {}
        
        # 确保使用评估转换而非训练增强
        if self.transform is None or 'RandomCrop' in str(self.transform.transforms):
            self.set_transforms(use_augmentation=False)
            
        self.model.eval()
        predictions = {}
        total_images = len(image_paths)
        
        dataset = ImageDataset(image_paths, [[0]] * len(image_paths), self.transform)
        dataloader = DataLoader(dataset, batch_size=32, shuffle=False)
        
        with torch.no_grad():
            for i, (images, _) in enumerate(dataloader):
                images = images.to(self.device)
                outputs = self.model(images)
                probs = torch.sigmoid(outputs)
                
                for j, prob in enumerate(probs):
                    idx = i * 32 + j
                    if idx < len(image_paths):
                        prob_np = prob.cpu().numpy()
                        predicted_labels = self.mlb.classes_[prob_np > 0.9]
                        predictions[image_paths[idx]] = predicted_labels.tolist()
                        
                        progress = (idx + 1) / total_images * 100
                        progress_text = f"正在处理: {progress:.1f}% ({idx + 1}/{total_images})"
                        if progress_callback:
                            progress_callback.emit(progress_text)
                        print(f"进度: {progress:.1f}% ({idx + 1}/{total_images}) - {os.path.basename(image_paths[idx])}: {', '.join(predicted_labels)}")
        
        return predictions
    
    def save_model(self, path):
        if self.model:
            torch.save({
                'model_state_dict': self.model.state_dict(),
                'mlb': self.mlb,
                'min_samples_per_label': self.min_samples_per_label
            }, path)
    
    def load_model(self, path):
        if os.path.exists(path):
            checkpoint = torch.load(path)
            self.mlb = checkpoint['mlb']
            self.min_samples_per_label = checkpoint.get('min_samples_per_label', 5)
            
            self.model = models.resnet50(pretrained=False)
            num_classes = len(self.mlb.classes_)
            self.model.fc = nn.Linear(self.model.fc.in_features, num_classes)
            self.model.load_state_dict(checkpoint['model_state_dict'])
            self.model = self.model.to(self.device)
            self.model.eval()
            
            # 确保有评估用的转换
            self.set_transforms(use_augmentation=False)
            
            return True
        return False 

