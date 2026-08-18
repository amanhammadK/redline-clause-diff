import torch
from torch.utils.data import Dataset
from transformers import AutoTokenizer

class LegalTextDataset(Dataset):
    """
    PyTorch Dataset for Legal Text Classification.
    """
    
    def __init__(self, texts: list, labels: list, tokenizer_name: str = "nlpaueb/legal-bert-base-uncased", max_length: int = 512):
        self.texts = texts
        self.labels = labels
        self.tokenizer = AutoTokenizer.from_pretrained(tokenizer_name)
        self.max_length = max_length
        
    def __len__(self):
        return len(self.texts)
        
    def __getitem__(self, idx):
        text = str(self.texts[idx])
        label = self.labels[idx]
        
        encoding = self.tokenizer(
            text,
            add_special_tokens=True,
            max_length=self.max_length,
            return_token_type_ids=False,
            padding='max_length',
            truncation=True,
            return_attention_mask=True,
            return_tensors='pt',
        )
        
        return {
            'input_ids': encoding['input_ids'].flatten(),
            'attention_mask': encoding['attention_mask'].flatten(),
            'labels': torch.tensor(label, dtype=torch.long)
        }
