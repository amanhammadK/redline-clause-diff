import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification

class LegalBERTSentimentModel:
    """
    Wrapper around LegalBERT for Sentiment Analysis.
    Default model: nlpaueb/legal-bert-base-uncased
    """
    
    def __init__(self, model_name: str = "nlpaueb/legal-bert-base-uncased", num_labels: int = 3, device: str = None):
        self.device = device if device else ("cuda" if torch.cuda.is_available() else "cpu")
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name, num_labels=num_labels)
        self.model.to(self.device)
        self.model.eval()

    def predict(self, text: str):
        """
        Predict sentiment/class for a given text.
        """
        inputs = self.tokenizer(text, return_tensors="pt", truncation=True, max_length=512, padding=True)
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        
        with torch.no.grad():
            outputs = self.model(**inputs)
            logits = outputs.logits
            predicted_class = torch.argmax(logits, dim=-1).item()
            
        return predicted_class

    def predict_batch(self, texts: list):
        """
        Predict sentiment/class for a batch of texts.
        """
        inputs = self.tokenizer(texts, return_tensors="pt", truncation=True, max_length=512, padding=True)
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        
        with torch.no.grad():
            outputs = self.model(**inputs)
            logits = outputs.logits
            predicted_classes = torch.argmax(logits, dim=-1).tolist()
            
        return predicted_classes
