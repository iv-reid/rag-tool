"""
Unit tests for VertexLLM adapter.

Tests Vertex AI Gemini LLM functionality with mocked clients.
"""
import pytest
from unittest.mock import Mock, patch, AsyncMock

from libs.gcp_adapters.vertex_llm import VertexLLM, VertexLLMFactory


class TestVertexLLM:
    """Test VertexLLM adapter."""

    @patch("libs.gcp_adapters.vertex_llm.vertexai.init")
    @patch("libs.gcp_adapters.vertex_llm.GenerativeModel")
    def test_initialization(
        self,
        mock_model_class,
        mock_vertex_init,
        mock_gcp_project_id,
        mock_gcp_region,
    ):
        """Test VertexLLM initialization."""
        llm = VertexLLM(
            project_id=mock_gcp_project_id,
            location=mock_gcp_region,
            model_name="gemini-1.5-flash",
            temperature=0.7,
        )

        assert llm.project_id == mock_gcp_project_id
        assert llm.location == mock_gcp_region
        assert llm.model_name == "gemini-1.5-flash"

        mock_vertex_init.assert_called_once_with(
            project=mock_gcp_project_id, location=mock_gcp_region
        )
        mock_model_class.assert_called_once_with("gemini-1.5-flash")

    @patch("libs.gcp_adapters.vertex_llm.vertexai.init")
    @patch("libs.gcp_adapters.vertex_llm.GenerativeModel")
    async def test_generate_non_streaming(
        self,
        mock_model_class,
        mock_vertex_init,
        mock_gcp_project_id,
    ):
        """Test non-streaming generation."""
        # Mock response
        mock_response = Mock()
        mock_response.text = "This is a generated response."

        mock_model = Mock()
        mock_model.generate_content = Mock(return_value=mock_response)
        mock_model_class.return_value = mock_model

        llm = VertexLLM(project_id=mock_gcp_project_id)
        result = await llm.generate("What is the capital of France?")

        assert result == "This is a generated response."
        mock_model.generate_content.assert_called_once()

        # Verify generation config
        call_args = mock_model.generate_content.call_args
        assert call_args[1]["stream"] is False

    @patch("libs.gcp_adapters.vertex_llm.vertexai.init")
    @patch("libs.gcp_adapters.vertex_llm.GenerativeModel")
    async def test_generate_with_context(
        self,
        mock_model_class,
        mock_vertex_init,
        mock_gcp_project_id,
    ):
        """Test generation with context."""
        mock_response = Mock()
        mock_response.text = "Based on the context provided, the answer is 42."

        mock_model = Mock()
        mock_model.generate_content = Mock(return_value=mock_response)
        mock_model_class.return_value = mock_model

        llm = VertexLLM(project_id=mock_gcp_project_id)
        result = await llm.generate(
            prompt="What is the answer?",
            context="Context: The answer to everything is 42.",
        )

        # Verify context was included
        call_args = mock_model.generate_content.call_args
        full_prompt = call_args[0][0]

        assert "Context:" in full_prompt
        assert "What is the answer?" in full_prompt

    @patch("libs.gcp_adapters.vertex_llm.vertexai.init")
    @patch("libs.gcp_adapters.vertex_llm.GenerativeModel")
    async def test_generate_stream(
        self,
        mock_model_class,
        mock_vertex_init,
        mock_gcp_project_id,
        mock_vertex_streaming_response,
    ):
        """Test streaming generation."""
        mock_model = Mock()
        mock_model.generate_content = Mock(return_value=mock_vertex_streaming_response)
        mock_model_class.return_value = mock_model

        llm = VertexLLM(project_id=mock_gcp_project_id)

        # Collect streamed chunks
        chunks = []
        async for chunk in llm.generate_stream("Tell me a story"):
            chunks.append(chunk)

        assert len(chunks) == 3
        assert chunks[0] == "This is "
        assert chunks[1] == "a streaming "
        assert chunks[2] == "response."

        # Verify streaming was enabled
        call_args = mock_model.generate_content.call_args
        assert call_args[1]["stream"] is True

    @patch("libs.gcp_adapters.vertex_llm.vertexai.init")
    @patch("libs.gcp_adapters.vertex_llm.GenerativeModel")
    async def test_generate_stream_with_context(
        self,
        mock_model_class,
        mock_vertex_init,
        mock_gcp_project_id,
        mock_vertex_streaming_response,
    ):
        """Test streaming generation with context."""
        mock_model = Mock()
        mock_model.generate_content = Mock(return_value=mock_vertex_streaming_response)
        mock_model_class.return_value = mock_model

        llm = VertexLLM(project_id=mock_gcp_project_id)

        chunks = []
        async for chunk in llm.generate_stream(
            prompt="Summarize",
            context="Context: Large document content here...",
        ):
            chunks.append(chunk)

        # Verify context was included
        call_args = mock_model.generate_content.call_args
        full_prompt = call_args[0][0]

        assert "Context:" in full_prompt
        assert "Summarize" in full_prompt

    @patch("libs.gcp_adapters.vertex_llm.vertexai.init")
    @patch("libs.gcp_adapters.vertex_llm.GenerativeModel")
    async def test_generate_with_template_streaming(
        self,
        mock_model_class,
        mock_vertex_init,
        mock_gcp_project_id,
        mock_vertex_streaming_response,
    ):
        """Test template-based generation with streaming."""
        mock_model = Mock()
        mock_model.generate_content = Mock(return_value=mock_vertex_streaming_response)
        mock_model_class.return_value = mock_model

        llm = VertexLLM(project_id=mock_gcp_project_id)

        template = "Context: {context}\nQuestion: {question}"
        context = "Retrieved documents..."

        result = await llm.generate_with_template(
            template=template,
            context=context,
            stream=True,
            question="What is the answer?",
        )

        # Result should be async iterator for streaming
        chunks = []
        async for chunk in result:
            chunks.append(chunk)

        assert len(chunks) == 3

    @patch("libs.gcp_adapters.vertex_llm.vertexai.init")
    @patch("libs.gcp_adapters.vertex_llm.GenerativeModel")
    async def test_generate_with_template_non_streaming(
        self,
        mock_model_class,
        mock_vertex_init,
        mock_gcp_project_id,
    ):
        """Test template-based generation without streaming."""
        mock_response = Mock()
        mock_response.text = "Template-based response."

        mock_model = Mock()
        mock_model.generate_content = Mock(return_value=mock_response)
        mock_model_class.return_value = mock_model

        llm = VertexLLM(project_id=mock_gcp_project_id)

        template = "Context: {context}\nQuestion: {question}"
        result = await llm.generate_with_template(
            template=template,
            context="Retrieved docs",
            stream=False,
            question="What is the answer?",
        )

        assert result == "Template-based response."

    @patch("libs.gcp_adapters.vertex_llm.vertexai.init")
    @patch("libs.gcp_adapters.vertex_llm.GenerativeModel")
    def test_get_model_info(
        self,
        mock_model_class,
        mock_vertex_init,
        mock_gcp_project_id,
        mock_gcp_region,
    ):
        """Test getting model information."""
        llm = VertexLLM(
            project_id=mock_gcp_project_id,
            location=mock_gcp_region,
            model_name="gemini-1.5-pro",
        )

        info = llm.get_model_info()

        assert info["model_name"] == "gemini-1.5-pro"
        assert info["provider"] == "vertex-ai"
        assert info["location"] == mock_gcp_region
        assert info["project_id"] == mock_gcp_project_id

    @patch("libs.gcp_adapters.vertex_llm.vertexai.init")
    @patch("libs.gcp_adapters.vertex_llm.GenerativeModel")
    def test_context_manager(
        self,
        mock_model_class,
        mock_vertex_init,
        mock_gcp_project_id,
    ):
        """Test context manager support."""
        with VertexLLM(project_id=mock_gcp_project_id) as llm:
            assert llm.project_id == mock_gcp_project_id

    def test_initialization_without_project_id(self, monkeypatch):
        """Test initialization fails without project ID."""
        monkeypatch.delenv("GCP_PROJECT_ID", raising=False)

        with pytest.raises(ValueError, match="GCP_PROJECT_ID must be set"):
            VertexLLM(project_id=None)


class TestVertexLLMFactory:
    """Test VertexLLMFactory."""

    @patch("libs.gcp_adapters.vertex_llm.vertexai.init")
    @patch("libs.gcp_adapters.vertex_llm.GenerativeModel")
    def test_create(
        self,
        mock_model_class,
        mock_vertex_init,
        mock_gcp_project_id,
    ):
        """Test factory create method."""
        llm = VertexLLMFactory.create(
            project_id=mock_gcp_project_id,
            location="us-central1",
            model_name="gemini-1.5-flash",
            temperature=0.8,
        )

        assert isinstance(llm, VertexLLM)
        assert llm.project_id == mock_gcp_project_id
        assert llm.model_name == "gemini-1.5-flash"

    @patch("libs.gcp_adapters.vertex_llm.vertexai.init")
    @patch("libs.gcp_adapters.vertex_llm.GenerativeModel")
    def test_create_from_env(
        self,
        mock_model_class,
        mock_vertex_init,
        monkeypatch,
        mock_gcp_project_id,
    ):
        """Test factory create_from_env method."""
        monkeypatch.setenv("GCP_PROJECT_ID", mock_gcp_project_id)
        monkeypatch.setenv("GCP_LOCATION", "europe-west1")
        monkeypatch.setenv("LLM_MODEL", "gemini-1.5-pro")
        monkeypatch.setenv("LLM_TEMPERATURE", "0.9")

        llm = VertexLLMFactory.create_from_env()

        assert llm.project_id == mock_gcp_project_id
        assert llm.location == "europe-west1"
        assert llm.model_name == "gemini-1.5-pro"

    @patch("libs.gcp_adapters.vertex_llm.vertexai.init")
    @patch("libs.gcp_adapters.vertex_llm.GenerativeModel")
    def test_create_from_env_defaults(
        self,
        mock_model_class,
        mock_vertex_init,
        monkeypatch,
        mock_gcp_project_id,
    ):
        """Test factory create_from_env with defaults."""
        monkeypatch.setenv("GCP_PROJECT_ID", mock_gcp_project_id)

        llm = VertexLLMFactory.create_from_env()

        # Should use defaults
        assert llm.location == "us-central1"
        assert llm.model_name == "gemini-1.5-flash"
