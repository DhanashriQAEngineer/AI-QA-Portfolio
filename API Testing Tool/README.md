# AI-Powered API Testing Tool

A comprehensive, AI-powered API testing tool that automatically generates and executes test cases for any REST API endpoint using Azure OpenAI.

## 🚀 Features

- **AI-Powered Test Generation**: Uses Azure OpenAI's GPT models to generate comprehensive test cases
- **Multiple Input Methods**: Manual entry, cURL import, and Swagger/OpenAPI import
- **Comprehensive Testing**: Generates functional, negative, boundary, security, and performance tests
- **Real-time Execution**: Execute generated test cases and get detailed results
- **Excel Export**: Download test results in Excel format
- **Modern UI**: Clean, responsive web interface

## 📋 Prerequisites

- Python 3.8+
- Azure OpenAI account with API access
- Flask web framework

## 🛠️ Installation

1. **Clone the repository:**
   ```bash
   git clone <your-repo-url>
   cd "API Testing Tool"
   ```

2. **Create a virtual environment:**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment variables:**
   Create a `.env` file in the root directory with your Azure OpenAI credentials:
   ```env
   AZURE_OPENAI_ENDPOINT=https://your-resource-name.openai.azure.com/
   AZURE_OPENAI_API_KEY=your-api-key-here
   AZURE_OPENAI_DEPLOYMENT=your-deployment-name
   AZURE_OPENAI_API_VERSION=2024-05-01-preview
   ```

## 🚀 Usage

1. **Start the application:**
   ```bash
   python app.py
   ```

2. **Open your browser:**
   Navigate to `http://localhost:5000`

3. **Test your API:**
   - **Manual Entry**: Fill in API details manually
   - **Import cURL**: Paste a cURL command to auto-populate fields
   - **Import Swagger**: Upload or paste Swagger/OpenAPI specification

4. **Generate Test Cases:**
   - Click "Generate Test Cases" for test generation only
   - Click "Generate & Execute Tests" for generation and immediate execution

5. **Review Results:**
   - View generated test cases with filtering and pagination
   - Execute individual tests or all tests at once
   - Download results in Excel format

## 📸 Screenshots

Check out the `screenshots/` folder for application interface examples:

- `1761917881945.png` - Main application interface
- `1761923559126.png` - Test results and execution view

## 📁 Project Structure

```
API Testing Tool/
├── app.py                          # Main Flask application
├── requirements.txt                # Python dependencies
├── .gitignore                      # Git ignore rules
├── README.md                       # This file
├── LICENSE                         # MIT License
├── env.example                     # Environment variables template
├── static/
│   ├── css/
│   │   └── style.css              # Application styles
│   └── js/
│       └── main.js                # Frontend JavaScript
├── templates/
│   └── index.html                 # Main HTML template
├── screenshots/
│   ├── 1761917881945.png          # Application screenshot 1
│   └── 1761923559126.png          # Application screenshot 2
└── GENERIC_API_TESTING_DOCUMENTATION.md
```

## 🔧 Configuration

### Azure OpenAI Setup

1. Create an Azure OpenAI resource in the Azure portal
2. Deploy a GPT model (e.g., gpt-4, gpt-3.5-turbo)
3. Note down your endpoint, API key, and deployment name
4. Update the `.env` file with these credentials

### Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `AZURE_OPENAI_ENDPOINT` | Your Azure OpenAI endpoint URL | Yes |
| `AZURE_OPENAI_API_KEY` | Your Azure OpenAI API key | Yes |
| `AZURE_OPENAI_DEPLOYMENT` | Your model deployment name | Yes |
| `AZURE_OPENAI_API_VERSION` | API version (default: 2024-05-01-preview) | No |

## 🧪 Test Case Types Generated

- **Functional Tests**: Basic API functionality validation
- **Negative Tests**: Error handling and edge cases
- **Boundary Tests**: Limit and boundary condition testing
- **Security Tests**: Authentication and authorization
- **Performance Tests**: Response time validation
- **Schema Validation**: JSON structure validation
- **Input Validation**: Parameter and data validation

## 📊 Supported HTTP Methods

- GET
- POST
- PUT
- PATCH
- DELETE

## 🔒 Security Features

- Bearer Token authentication
- API Key authentication
- Basic Authentication
- Custom header support

## 📈 Performance Monitoring

- Response time measurement
- Status code validation
- Error rate tracking
- Test execution statistics

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add some amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🆘 Troubleshooting

### Common Issues:

1. **"Failed to connect to server"**
   - Ensure Flask app is running on port 5000
   - Check if port 5000 is available

2. **"OpenAI API errors"**
   - Verify your Azure OpenAI credentials in `.env`
   - Check your Azure OpenAI quota and limits

3. **"Module not found"**
   - Ensure all dependencies are installed: `pip install -r requirements.txt`
   - Activate your virtual environment

4. **"Permission denied"**
   - On Windows, run command prompt as Administrator
   - On Linux/Mac, use `sudo` if needed

## 📞 Support

For support, please open an issue on GitHub or contact the development team.

## 🔄 Version History

- **v1.0.0**: Initial release with AI-powered test generation
- Core functionality for API testing
- Multiple import methods
- Excel export feature

---

**Built with ❤️ using Flask, OpenAI, and modern web technologies.**

Updated API Testing Tool module