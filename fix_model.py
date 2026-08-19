import onnx

# Load the broken model
model = onnx.load("models/arcfaceresnet100-8.onnx")

# Loop through every operation in the model
for node in model.graph.node:
    if node.op_type == "BatchNormalization":
        # Find the 'spatial' attribute and set it to 1 (True)
        for attr in node.attribute:
            if attr.name == "spatial":
                attr.i = 1 

# Save the fixed version
onnx.save(model, "models/arcface_fixed.onnx")
print("✅ Model patched successfully! Update your code to use 'arcface_fixed.onnx'.")