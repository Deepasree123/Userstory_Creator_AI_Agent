import re
from difflib import SequenceMatcher

class StoryValidator:
    """Validates user stories against INVEST criteria and other quality metrics."""
    
    @staticmethod
    def validate_invest_criteria(story_text):
        """
        Validates a user story against INVEST criteria.
        Returns: dict with pass/fail for each criterion and overall score.
        """
        results = {
            'Independent': False,
            'Negotiable': False,
            'Valuable': False,
            'Estimable': False,
            'Small': False,
            'Testable': False,
            'overall_score': 0,
            'feedback': []
        }
        
        story_lower = story_text.lower()
        word_count = len(story_text.split())
        
        # Check Independent - should not have dependencies on other stories
        if 'depend' not in story_lower and 'dependent' not in story_lower:
            results['Independent'] = True
        else:
            results['feedback'].append('⚠️ Independent: Story appears to have dependencies on other stories.')
        
        # Check Negotiable - should be flexible, not overly prescriptive
        prescriptive_words = ['must have', 'must use', 'must be', 'shall', 'requirement', 'mandatory']
        prescriptive_count = sum(1 for word in prescriptive_words if word in story_lower)
        if prescriptive_count <= 2:
            results['Negotiable'] = True
        else:
            results['feedback'].append('⚠️ Negotiable: Story is too prescriptive; leave room for negotiation.')
        
        # Check Valuable - should have clear business value
        valuable_indicators = ['benefit', 'value', 'enable', 'improve', 'enhance', 'increase', 'reduce', 'so that']
        valuable_found = any(indicator in story_lower for indicator in valuable_indicators)
        if valuable_found:
            results['Valuable'] = True
        else:
            results['feedback'].append('⚠️ Valuable: Story lacks clear business value or benefit.')
        
        # Check Estimable - should be clear enough to estimate
        unclear_terms = ['vague', 'undefined', 'unclear', 'tbd', 'to be determined']
        has_unclear = any(term in story_lower for term in unclear_terms)
        has_acceptance_criteria = 'acceptance criteria' in story_lower or 'given' in story_lower or 'when' in story_lower
        if not has_unclear and has_acceptance_criteria:
            results['Estimable'] = True
        else:
            results['feedback'].append('⚠️ Estimable: Add acceptance criteria or clarify acceptance conditions.')
        
        # Check Small - typically should be completable in one sprint
        # Stories with 100-300 words are typically appropriately sized
        if 50 < word_count < 400:
            results['Small'] = True
        else:
            results['feedback'].append(f'⚠️ Small: Story is {word_count} words. Aim for 100-300 words for better sizing.')
        
        # Check Testable - should have clear acceptance criteria
        test_indicators = ['test', 'given', 'when', 'then', 'acceptance criteria', 'scenario']
        has_test_info = any(indicator in story_lower for indicator in test_indicators)
        if has_test_info:
            results['Testable'] = True
        else:
            results['feedback'].append('⚠️ Testable: Add test scenarios or acceptance criteria to make it testable.')
        
        # Calculate overall score
        passed = sum(1 for key in ['Independent', 'Negotiable', 'Valuable', 'Estimable', 'Small', 'Testable'] 
                     if results[key])
        results['overall_score'] = (passed / 6) * 100
        
        return results
    
    @staticmethod
    def estimate_story_points(story_text):
        """
        Estimates story points (1-21 Fibonacci scale) based on various factors.
        Returns: estimated story points and reasoning.
        """
        factors = {
            'complexity': 0,
            'word_count': 0,
            'technical_terms': 0,
            'dependencies': 0,
            'unknowns': 0
        }
        
        story_lower = story_text.lower()
        word_count = len(story_text.split())
        
        # Complexity based on keywords
        complex_keywords = ['api', 'integration', 'database', 'migration', 'refactor', 'performance', 
                           'security', 'authentication', 'encryption', 'complex', 'difficult']
        factors['complexity'] = sum(1 for keyword in complex_keywords if keyword in story_lower)
        
        # Word count factor
        if word_count < 100:
            factors['word_count'] = 1
        elif word_count < 200:
            factors['word_count'] = 2
        elif word_count < 300:
            factors['word_count'] = 3
        else:
            factors['word_count'] = 4
        
        # Technical terms
        technical_terms = ['algorithm', 'database', 'api', 'cache', 'queue', 'batch', 'async', 'microservice']
        factors['technical_terms'] = sum(1 for term in technical_terms if term in story_lower)
        
        # Dependencies
        if 'depend' in story_lower:
            factors['dependencies'] = 2
        
        # Unknowns
        unknown_terms = ['research', 'investigate', 'explore', 'poc', 'prototype', 'tbd', 'unknown']
        factors['unknowns'] = sum(1 for term in unknown_terms if term in story_lower)
        
        # Calculate base points
        base_points = 2 + factors['word_count'] + factors['complexity']
        
        # Add weights for other factors
        total_points = base_points + factors['technical_terms'] + factors['dependencies'] + factors['unknowns']
        
        # Map to Fibonacci scale (1, 2, 3, 5, 8, 13, 21)
        fibonacci = [1, 2, 3, 5, 8, 13, 21]
        estimated_points = min(fibonacci, key=lambda x: abs(x - total_points))
        
        return {
            'story_points': estimated_points,
            'factors': factors,
            'reasoning': f'Estimated based on complexity({factors["complexity"]}), size({factors["word_count"]}), and technical aspects.'
        }


class DuplicateDetector:
    """Detects duplicate requirements and user stories."""
    
    @staticmethod
    def similarity_ratio(text1, text2):
        """Returns similarity ratio between two texts (0-1)."""
        return SequenceMatcher(None, text1.lower(), text2.lower()).ratio()
    
    @staticmethod
    def detect_duplicates(text_list, threshold=0.75):
        """
        Detects duplicate or very similar items in a list of texts.
        Returns: list of duplicate groups.
        """
        duplicates = []
        processed = set()
        
        for i, text1 in enumerate(text_list):
            if i in processed:
                continue
            
            duplicates_group = [i]
            for j, text2 in enumerate(text_list[i+1:], start=i+1):
                if j in processed:
                    continue
                
                ratio = DuplicateDetector.similarity_ratio(text1, text2)
                if ratio >= threshold:
                    duplicates_group.append(j)
                    processed.add(j)
            
            if len(duplicates_group) > 1:
                duplicates.append(duplicates_group)
                processed.add(i)
        
        return duplicates
    
    @staticmethod
    def detect_requirement_duplicates(requirements_text, threshold=0.75):
        """
        Detects duplicate requirements in input text.
        Returns: duplicate warning with indices and similarity scores.
        """
        # Split requirements by common delimiters
        requirements = re.split(r'(?:^|\n)(?:REQ[A-Z]*[-\d]*:|#|[•\-\*])\s*', requirements_text, flags=re.MULTILINE)
        requirements = [req.strip() for req in requirements if req.strip() and len(req.strip()) > 10]
        
        duplicates = DuplicateDetector.detect_duplicates(requirements, threshold)
        
        result = {
            'has_duplicates': len(duplicates) > 0,
            'duplicate_groups': [],
            'total_requirements': len(requirements),
            'potential_duplicates': len(duplicates)
        }
        
        for group in duplicates:
            group_info = {
                'indices': group,
                'samples': [requirements[i][:100] + '...' for i in group],
                'similarity': DuplicateDetector.similarity_ratio(requirements[group[0]], requirements[group[1]])
            }
            result['duplicate_groups'].append(group_info)
        
        return result
