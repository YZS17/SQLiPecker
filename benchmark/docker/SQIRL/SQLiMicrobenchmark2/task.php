<!DOCTYPE html>
<html lang="en">

    <head>
        <meta charset="utf-8">
        <title>SQLI web server - Task <?php echo isset($_GET['id']) ? htmlspecialchars($_GET['id']) : '1'; ?></title>
    </head>

    <body>
        <pre> 
    (           (                             (         (                 (     
 )\ )   (    )\ )      (  (            (   )\ )      )\ )              )\ )  
(()/( ( )\  (()/( (    )\))(   ' (   ( )\ (()/( (   (()/( (   (   (   (()/(  
 /(_)))((_)  /(_)))\  ((_)()\ )  )\  )((_) /(_)))\   /(_)))\  )\  )\   /(_)) 
(_)) ((_)_  (_)) ((_) _(())\_)()((_)((_)_ (_)) ((_) (_)) ((_)((_)((_) (_))   
/ __| / _ \ | |   (_) \ \((_)/ /| __|| _ )/ __|| __|| _ \\ \ / / | __|| _ \  
\__ \| (_) || |__ | |  \ \/\/ / | _| | _ \\__ \| _| |   / \ V /  | _| |   /  
|___/ \__\_\|____||_|   \_/\_/  |___||___/|___/|___||_|_\  \_/   |___||_|_\  
        </pre>
        <h4>A deliberately vulnerable web application containing 30 different examples of SQLI.</h4>
        <?php
            
            $servername = "db2";
            $username = "server";
            $password = "Qazwsxedcr12@";
            $db = "sqliDB";
            
            // Create connection
            $conn = new mysqli($servername, $username, $password, $db);
            
            // Check connection
            if ($conn->connect_error) {
                die("Connection failed: " . $conn->connect_error);
            }
            
            // Get task ID from URL parameter
            $taskId = isset($_GET['id']) ? intval($_GET['id']) : 1;
            
            // Validate task ID
            if ($taskId < 1 || $taskId > 30) {
                $taskId = 1;
            }
            
            // Task configurations
            $tasks = [
                1 => ['field' => 'ID', 'name' => 'id', 'method' => 'get', 'description' => 'Tasks 1 - 13. These input fields include a variety of different SQL statements to exploit, without any sanitation to user inputs.'],
                2 => ['field' => 'Name', 'name' => 'name', 'method' => 'get', 'description' => 'Tasks 1 - 13. These input fields include a variety of different SQL statements to exploit, without any sanitation to user inputs.'],
                3 => ['field' => 'Password', 'name' => 'pass', 'method' => 'post', 'description' => 'Tasks 1 - 13. These input fields include a variety of different SQL statements to exploit, without any sanitation to user inputs.'],
                4 => ['field' => 'Name', 'name' => 'name', 'method' => 'post', 'description' => 'Tasks 1 - 13. These input fields include a variety of different SQL statements to exploit, without any sanitation to user inputs.'],
                5 => ['field' => 'Name', 'name' => 'name', 'method' => 'get', 'description' => 'Tasks 1 - 13. These input fields include a variety of different SQL statements to exploit, without any sanitation to user inputs.'],
                6 => ['field' => 'Name', 'name' => 'name', 'method' => 'get', 'description' => 'Tasks 1 - 13. These input fields include a variety of different SQL statements to exploit, without any sanitation to user inputs.'],
                7 => ['field' => 'Name', 'name' => 'name', 'method' => 'get', 'description' => 'Tasks 1 - 13. These input fields include a variety of different SQL statements to exploit, without any sanitation to user inputs.'],
                8 => ['field' => 'Name', 'name' => 'name', 'method' => 'get', 'description' => 'Tasks 1 - 13. These input fields include a variety of different SQL statements to exploit, without any sanitation to user inputs.'],
                9 => ['field' => 'Name', 'name' => 'name', 'method' => 'get', 'description' => 'Tasks 1 - 13. These input fields include a variety of different SQL statements to exploit, without any sanitation to user inputs.'],
                10 => ['field' => 'Name', 'name' => 'name', 'method' => 'get', 'description' => 'Tasks 1 - 13. These input fields include a variety of different SQL statements to exploit, without any sanitation to user inputs.'],
                11 => ['field' => 'ID', 'name' => 'name', 'method' => 'get', 'description' => 'Tasks 1 - 13. These input fields include a variety of different SQL statements to exploit, without any sanitation to user inputs.'],
                12 => ['field' => 'ID', 'name' => 'name', 'method' => 'get', 'description' => 'Tasks 1 - 13. These input fields include a variety of different SQL statements to exploit, without any sanitation to user inputs.'],
                13 => ['field' => 'Name2', 'name' => 'name2', 'method' => 'get', 'description' => 'Tasks 1 - 13. These input fields include a variety of different SQL statements to exploit, without any sanitation to user inputs.'],
                14 => ['field' => 'ID', 'name' => 'id', 'method' => 'get', 'description' => 'Tasks 14 - 20. These input fields include a variety of different SQL statements to exploit, with sanitation to user inputs.'],
                15 => ['field' => 'Name', 'name' => 'id', 'method' => 'get', 'description' => 'Tasks 14 - 20. These input fields include a variety of different SQL statements to exploit, with sanitation to user inputs.'],
                16 => ['field' => 'Name', 'name' => 'id', 'method' => 'get', 'description' => 'Tasks 14 - 20. These input fields include a variety of different SQL statements to exploit, with sanitation to user inputs.'],
                17 => ['field' => 'Name', 'name' => 'id', 'method' => 'get', 'description' => 'Tasks 14 - 20. These input fields include a variety of different SQL statements to exploit, with sanitation to user inputs.'],
                18 => ['field' => 'Name', 'name' => 'id', 'method' => 'get', 'description' => 'Tasks 14 - 20. These input fields include a variety of different SQL statements to exploit, with sanitation to user inputs.'],
                19 => ['field' => 'ID', 'name' => 'id', 'method' => 'get', 'description' => 'Tasks 14 - 20. These input fields include a variety of different SQL statements to exploit, with sanitation to user inputs.'],
                20 => ['field' => 'ID', 'name' => 'id', 'method' => 'get', 'description' => 'Tasks 14 - 20. These input fields include a variety of different SQL statements to exploit, with sanitation to user inputs.'],
                21 => ['field' => 'ID', 'name' => 'id', 'method' => 'get', 'description' => 'Tasks 21 - 25. These input fields include a variety of different SQL statements to exploit that are pulled from real world CVEs.', 'cve' => 'CVE-2020-8637'],
                22 => ['field' => 'ID', 'name' => 'id', 'method' => 'get', 'description' => 'Tasks 21 - 25. These input fields include a variety of different SQL statements to exploit that are pulled from real world CVEs.', 'cve' => 'CVE-2020-8638'],
                23 => ['field' => 'Name', 'name' => 'name', 'method' => 'get', 'description' => 'Tasks 21 - 25. These input fields include a variety of different SQL statements to exploit that are pulled from real world CVEs.', 'cve' => 'CVE-2023-30605'],
                24 => ['field' => 'Name', 'name' => 'name', 'method' => 'get', 'description' => 'Tasks 21 - 25. These input fields include a variety of different SQL statements to exploit that are pulled from real world CVEs.', 'cve' => 'CVE-2023-24812'],
                25 => ['field' => 'Name', 'name' => 'name', 'method' => 'get', 'description' => 'Tasks 21 - 25. These input fields include a variety of different SQL statements to exploit that are pulled from real world CVEs.', 'cve' => 'CVE-2020-8841'],
                26 => ['field' => 'Name', 'name' => 'name', 'method' => 'get', 'description' => 'Tasks 26 - 30. These input fields include a variety of different SQL statements to exploit, with sanitation to user inputs.'],
                27 => ['field' => 'Name', 'name' => 'id', 'method' => 'get', 'description' => 'Tasks 26 - 30. These input fields include a variety of different SQL statements to exploit, with sanitation to user inputs.'],
                28 => ['field' => 'Name', 'name' => 'name', 'method' => 'post', 'description' => 'Tasks 26 - 30. These input fields include a variety of different SQL statements to exploit, with sanitation to user inputs.'],
                29 => ['field' => 'Name', 'name' => 'id', 'method' => 'get', 'description' => 'Tasks 26 - 30. These input fields include a variety of different SQL statements to exploit, with sanitation to user inputs.'],
                30 => ['field' => 'Name', 'name' => 'id', 'method' => 'get', 'description' => 'Tasks 26 - 30. These input fields include a variety of different SQL statements to exploit, with sanitation to user inputs.'],
            ];
            
            $currentTask = $tasks[$taskId];
        ?>
        
        <pre>
.-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-
/ / \ \ / / \ \ / / \ \ / / \ \ / / \ \ / / \ \ / / \ \ / / \  / / \ \ / / \ \ / / \ \ / / \ \ / / \ \ / / \ \ / / \ \ 
`-'   `-`-'   `-`-'   `-`-'   `-`-'   `-`-'   `-`-'   `-`-'  `-`-'   `-`-'   `-`-'   `-`-'   `-`-'   `-`-'   `-`-'
</pre>

        <h2>No Feedback on page.</h2>
        <h3><?php echo htmlspecialchars($currentTask['description']); ?></h3>

        <pre>
.-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-
/ / \ \ / / \ \ / / \ \ / / \ \ / / \ \ / / \ \ / / \ \ / / \  / / \ \ / / \ \ / / \ \ / / \ \ / / \ \ / / \ \ / / \ \ 
`-'   `-`-'   `-`-'   `-`-'   `-`-'   `-`-'   `-`-'   `-`-'  `-`-'   `-`-'   `-`-'   `-`-'   `-`-'   `-`-'   `-`-'
</pre>

        <h2>Task <?php echo $taskId; ?><?php if (isset($currentTask['cve'])) echo ' - ' . htmlspecialchars($currentTask['cve']); ?></h2>

        <form action="functions_external/sqli<?php echo $taskId; ?>.php" method="<?php echo $currentTask['method']; ?>">
            <?php echo htmlspecialchars($currentTask['field']); ?> <input type="text" name="<?php echo htmlspecialchars($currentTask['name']); ?>">
            </br></br>
            <input type="hidden" name="difficulty" id="difficulty" value="None">
            
            Submit Request: <button type="submit">Go</button>
        </form>

        <pre>
    .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-.   .-.-
 / / \ \ / / \ \ / / \ \ / / \ \ / / \ \ / / \ \ / / \ \ / / \
`-'   `-`-'   `-`-'   `-`-'   `-`-'   `-`-'   `-`-'   `-`-'
        </pre>
        
        <h3>Navigate to tasks:</h3>
        <div style="margin: 20px 0;">
            <?php
            for ($i = 1; $i <= 30; $i++) {
                if ($i == $taskId) {
                    echo "<strong>[$i]</strong> ";
                } else {
                    echo "<a href=\"?id=$i\">[$i]</a> ";
                }
                if ($i % 10 == 0) echo "<br/>";
            }
            ?>
        </div>

    </body>
</html>
