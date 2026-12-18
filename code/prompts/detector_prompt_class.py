"""
DetectorPrompt class - Prompt templates for SQLiPecker
This file contains only the actively used prompt templates.
"""

import dataclasses


# Template for test page information
test_page_template = """ When I test the webpage using the following payload:
{Payload}
The main content of the webpage changes to:
{Result}"""


@dataclasses.dataclass
class DetectorPrompt():
    """
    Prompt template class for detector functionality.
    Only contains the test_page method which is actively used in env_agent.py
    """
    
    def test_page(payload, result):
        """
        Format test page information with payload and result.
        
        Args:
            payload: The test payload used
            result: The webpage response after testing
            
        Returns:
            Formatted string describing the test
        """
        return test_page_template.format(Payload=payload, Result=result)
