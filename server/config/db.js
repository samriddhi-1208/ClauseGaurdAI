const mongoose = require('mongoose');

global.isMongoConnected = false;

const connectDB = async () => {
  const mongoURI = process.env.MONGO_URI || 'mongodb://127.0.0.1:27017/clauseguard';
  const isProduction = process.env.NODE_ENV === 'production';

  try {
    mongoose.set('strictQuery', false);
    await mongoose.connect(mongoURI, {
      serverSelectionTimeoutMS: 5000
    });
    global.isMongoConnected = true;
    console.log('[Database] MongoDB connected successfully.');
  } catch (error) {
    global.isMongoConnected = false;
    if (isProduction) {
      console.error(`[Database Error] MongoDB connection failed in production (${error.message}). Exiting.`);
      process.exit(1);
    }
    console.warn(`[Database Notice] MongoDB connection failed (${error.message}). Using Local JSON Fallback persistence layer (development only).`);
  }
};

module.exports = connectDB;
