import tensorflow as tf

model = tf.keras.models.load_model("models/tablet_model.keras")
both = tf.keras.Model(model.input, [model.output, model.get_layer("features").output])
converter = tf.lite.TFLiteConverter.from_keras_model(both)
open("models/tablet_model.tflite", "wb").write(converter.convert())
print("DONE")