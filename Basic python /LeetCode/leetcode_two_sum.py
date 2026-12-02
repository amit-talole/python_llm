# Example 1:

# Input: nums = [2,7,11,15], target = 9

# Output: [0,1]

class Solution:
    def twoSum(self,nums:list[int],target:int):
        seen : dict[int, int] = {}
        for i, num in enumerate(nums):
            if target - num in seen : 
                return [seen[target - num], i]
            else:
                seen[num] = i
        return []

subject = Solution()
print (subject.twoSum([2,7,11,15], 9))
