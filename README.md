# AI-Based Smart Waste Collection Prediction and Route Optimization System

## Project Overview
The AI-Based Smart Waste Collection Prediction and Route Optimization System is a software-based application designed to improve waste collection efficiency using data analysis, machine learning, and route optimization.

The system monitors simulated waste-bin readings, predicts future fill levels, identifies bins requiring collection, and helps generate optimized collection routes.

## Features
- Smart dashboard for monitoring waste bins.
- Simulated waste-bin fill-level and odor monitoring.
- Map visualization using Leaflet and OpenStreetMap.
- Machine learning-based waste fill-level prediction.
- Intelligent collection priority calculation.
- Genetic Algorithm-based route optimization.
- Analytics and graphical reports.
- Waste collection history management.

## Technologies Used
- **Frontend:** HTML, CSS, JavaScript, Bootstrap
- **Backend:** Python, Flask
- **Database:** SQLite
- **Machine Learning:** Scikit-learn
- **Optimization:** Genetic Algorithm
- **Maps:** Leaflet.js, OpenStreetMap
- **Charts:** Chart.js

## Project Type
Software-only academic capstone project.

**Note:** Bin readings and locations are simulated for demonstration. No physical IoT hardware or real sensor integration is required.

## Installation and Setup

1. Clone the repository:

   ```bash
   git clone https://github.com/ganeshdesai-2006/Smart-Waste-Management.git
   ```

2. Open the project folder:

   ```bash
   cd Smart-Waste-Management
   ```

3. Create a virtual environment:

   ```bash
   python -m venv venv
   ```

4. Activate the virtual environment on Windows:

   ```powershell
   .\venv\Scripts\Activate.ps1
   ```

5. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

6. Run the application:

   ```bash
   python app.py
   ```

7. Open your browser:

   ```text
   http://127.0.0.1:5000
   ```

## Future Enhancements
- Integration with real-time IoT sensors.
- Actual GPS-based bin locations.
- Road-network-based route optimization.
- Mobile application for collection staff.

## Author
**Ganesh Desai**

## License
This project is developed for academic purposes.
